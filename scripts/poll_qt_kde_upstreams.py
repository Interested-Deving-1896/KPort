"""Poll configured or catalog-discovered Qt and KDE Git refs without modifying upstreams."""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from lib.build.kde_experimental_staging import DiscoveryError, discover_origin

TARGET_MAJOR = 7


def is_target_major(ref: str, major: int = TARGET_MAJOR) -> bool:
    return bool(re.search(rf"(?:^|[/_-])v?{major}(?:[._-]|$)", ref.lower()))


def catalog_to_config(catalog: dict[str, Any]) -> dict[str, Any]:
    """Convert the independently sourced Qt/KDE inventories into poll inputs."""
    catalogs = catalog.get("catalogs")
    if not isinstance(catalogs, dict) or not {"qt", "kde"}.issubset(catalogs):
        raise DiscoveryError("catalog must contain separate qt and kde inventories")
    sources = {}
    for family in ("qt", "kde"):
        repositories = catalogs[family].get("repositories")
        if not isinstance(repositories, list) or not repositories:
            raise DiscoveryError(f"catalog {family}: repositories must be a non-empty list")
        normalized = []
        seen = set()
        for repository in repositories:
            if not isinstance(repository, dict):
                raise DiscoveryError(f"catalog {family}: repository entry must be an object")
            name, origin = repository.get("identifier"), repository.get("origin")
            if not isinstance(name, str) or not name or not isinstance(origin, str) or not origin.startswith("https://"):
                raise DiscoveryError(f"catalog {family}: each entry needs an identifier and HTTPS origin")
            if name in seen:
                raise DiscoveryError(f"catalog {family}: duplicate repository identifier {name}")
            seen.add(name)
            normalized.append({"name": name, "origin": origin})
        sources[family] = {"publisher": catalogs[family].get("publisher", family), "repositories": normalized}
    return {
        "sources": sources,
        "poll_interval": "daily",
        "policy": catalog.get("policy", {}),
        "scope_note": "Discovered from the upstream Qt supermodule and KDE Invent repo-metadata catalogs.",
    }


def _poll_repository(repository: dict[str, Any], family: str, baseline_sources: dict[str, Any], baseline_available: bool, runner=None) -> tuple[str, dict[str, Any]]:
    name, origin = repository["name"], repository["origin"]
    discovery = discover_origin(origin) if runner is None else discover_origin(origin, runner)
    refs = discovery.get("refs", [])
    tags = [ref for ref in refs if ref["ref"].startswith("refs/tags/")]
    prereleases = [ref for ref in tags if ref["state"] in ("alpha", "beta", "release-candidate")]
    previous = baseline_sources.get(family, {}).get("repositories", {}).get(name, {})
    previous_tags = {ref["ref"]: ref["sha"] for ref in previous.get("refs", []) if ref["ref"].startswith("refs/tags/")}
    new_tags = [{"ref": ref["ref"], "sha": ref["sha"], "state": ref["state"]} for ref in tags if baseline_available and ref["ref"] not in previous_tags]
    changed_tags = [{"ref": ref["ref"], "previous_sha": previous_tags[ref["ref"]], "sha": ref["sha"]} for ref in tags if baseline_available and ref["ref"] in previous_tags and previous_tags[ref["ref"]] != ref["sha"]]
    target_refs = [ref for ref in tags if is_target_major(ref["ref"])]
    return name, {
        "origin": origin,
        "availability": discovery["availability"],
        "ref_count": len(refs),
        "tag_count": len(tags),
        "prerelease_count": len(prereleases),
        "target_major_tag_candidates": target_refs,
        "new_tags_since_baseline": new_tags,
        "changed_tags_since_baseline": changed_tags,
        "refs": refs,
        **({"error": discovery["error"]} if "error" in discovery else {}),
    }


def poll(config: dict[str, Any], runner=None, baseline: dict[str, Any] | None = None, workers: int = 8) -> dict[str, Any]:
    sources = config.get("sources")
    if not isinstance(sources, dict) or not {"qt", "kde"}.issubset(sources):
        raise DiscoveryError("sources must define both qt and kde")
    if workers < 1 or workers > 32:
        raise DiscoveryError("workers must be between 1 and 32")
    baseline_sources = baseline.get("sources", {}) if isinstance(baseline, dict) else {}
    baseline_available = bool(baseline_sources)
    report = {
        "schema_version": 1,
        "observed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "target_major": TARGET_MAJOR,
        "baseline_available": baseline_available,
        "poll_interval": config.get("poll_interval", "unspecified"),
        "sources": {},
        "policy": config.get("policy", {}),
        "scope_note": config.get("scope_note", ""),
        "workers": workers,
    }
    for family in ("qt", "kde"):
        family_config = sources[family]
        repositories = family_config.get("repositories", [])
        if not repositories:
            raise DiscoveryError(f"{family}: no repositories configured")
        ordered = sorted(repositories, key=lambda item: item["name"])
        entries = {}
        # Bounded concurrency keeps a large catalog poll practical without
        # creating an unbounded burst against either upstream Git service.
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [
                pool.submit(_poll_repository, repository, family, baseline_sources, baseline_available, runner)
                for repository in ordered
            ]
            for future in concurrent.futures.as_completed(futures):
                name, entry = future.result()
                entries[name] = entry
        report["sources"][family] = {
            "publisher": family_config.get("publisher", family),
            "repositories": {name: entries[name] for name in sorted(entries)},
            "repositories_with_unknown_status": sorted(name for name, entry in entries.items() if entry["availability"] == "unknown"),
        }
    canonical = json.dumps(report, sort_keys=True, separators=(",", ":")).encode()
    report["snapshot_sha256"] = hashlib.sha256(canonical).hexdigest()
    return report


def unknown_repositories(report: dict[str, Any]) -> dict[str, list[str]]:
    """Return incomplete source observations by upstream family."""
    return {
        family: data.get("repositories_with_unknown_status", [])
        for family, data in report.get("sources", {}).items()
        if data.get("repositories_with_unknown_status", [])
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="config/qt-kde-upstream-monitor.json")
    parser.add_argument("--catalog", help="poll every Qt and KDE origin in a generated source catalog")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--output", default="upstream-monitor-report.json")
    parser.add_argument("--baseline", default="upstream-monitor-baseline.json")
    parser.add_argument("--require-complete", action="store_true", help="fail after writing evidence if any repository status is unknown")
    args = parser.parse_args(argv)
    try:
        if args.catalog:
            config = catalog_to_config(json.loads(Path(args.catalog).read_text(encoding="utf-8")))
        else:
            config = json.loads(Path(args.config).read_text(encoding="utf-8"))
        baseline_path = Path(args.baseline)
        baseline = json.loads(baseline_path.read_text(encoding="utf-8")) if baseline_path.exists() else None
        report = poll(config, baseline=baseline, workers=args.workers)
        Path(args.output).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print("Observed at: " + report["observed_at"] + " (baseline available: " + str(report["baseline_available"]) + ")")
        for family in ("qt", "kde"):
            data = report["sources"][family]
            unknown = len(data["repositories_with_unknown_status"])
            print(family.upper() + ": " + str(len(data["repositories"])) + " repositories; " + str(unknown) + " unknown")
            for name, entry in data["repositories"].items():
                if entry["target_major_tag_candidates"] or entry["new_tags_since_baseline"] or entry["changed_tags_since_baseline"] or entry["availability"] == "unknown":
                    print(name + ": " + entry["availability"] + "; " + str(entry["tag_count"]) + " tags; " + str(entry["prerelease_count"]) + " prerelease; " + str(len(entry["target_major_tag_candidates"])) + " target-major candidates; " + str(len(entry["new_tags_since_baseline"])) + " new tags")
        print("Snapshot SHA-256: " + report["snapshot_sha256"])
        incomplete = unknown_repositories(report)
        if args.require_complete and incomplete:
            count = sum(len(names) for names in incomplete.values())
            print(f"refusing to advance baseline: {count} repository observations are unknown", file=sys.stderr)
            return 3
    except (OSError, json.JSONDecodeError, KeyError, TypeError, DiscoveryError) as exc:
        print("upstream poll failed: " + str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
