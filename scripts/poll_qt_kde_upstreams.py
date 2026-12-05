"""Poll configured upstream Qt and KDE Git refs without modifying upstreams."""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, re, sys
from pathlib import Path
from typing import Any
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
from lib.build.kde_experimental_staging import DiscoveryError, discover_origin
TARGET_MAJOR = 7
def is_target_major(ref: str, major: int = TARGET_MAJOR) -> bool:
    return bool(re.search(rf"(?:^|[/_-])v?{major}(?:[._-]|$)", ref.lower()))
def poll(config: dict[str, Any], runner=None, baseline: dict[str, Any] | None = None) -> dict[str, Any]:
    sources = config.get("sources")
    if not isinstance(sources, dict) or not {"qt", "kde"}.issubset(sources): raise DiscoveryError("sources must define both qt and kde")
    baseline_sources = baseline.get("sources", {}) if isinstance(baseline, dict) else {}
    baseline_available = bool(baseline_sources)
    report = {"schema_version": 1, "observed_at": dt.datetime.now(dt.timezone.utc).isoformat(), "target_major": TARGET_MAJOR, "baseline_available": baseline_available, "poll_interval": config.get("poll_interval", "unspecified"), "sources": {}, "policy": config.get("policy", {}), "scope_note": config.get("scope_note", "")}
    for family in ("qt", "kde"):
        family_config = sources[family]; repositories = family_config.get("repositories", [])
        if not repositories: raise DiscoveryError(f"{family}: no repositories configured")
        entries = {}
        for repository in sorted(repositories, key=lambda item: item["name"]):
            name, origin = repository["name"], repository["origin"]
            discovery = discover_origin(origin) if runner is None else discover_origin(origin, runner)
            refs = discovery.get("refs", []); tags = [ref for ref in refs if ref["ref"].startswith("refs/tags/")]
            prereleases = [ref for ref in tags if ref["state"] in ("alpha", "beta", "release-candidate")]
            previous = baseline_sources.get(family, {}).get("repositories", {}).get(name, {})
            previous_tags = {ref["ref"]: ref["sha"] for ref in previous.get("refs", []) if ref["ref"].startswith("refs/tags/")}
            new_tags = [{"ref": ref["ref"], "sha": ref["sha"], "state": ref["state"]} for ref in tags if baseline_available and ref["ref"] not in previous_tags]
            changed_tags = [{"ref": ref["ref"], "previous_sha": previous_tags[ref["ref"]], "sha": ref["sha"]} for ref in tags if baseline_available and ref["ref"] in previous_tags and previous_tags[ref["ref"]] != ref["sha"]]
            target_refs = [ref for ref in tags if is_target_major(ref["ref"])]
            entries[name] = {"origin": origin, "availability": discovery["availability"], "ref_count": len(refs), "tag_count": len(tags), "prerelease_count": len(prereleases), "target_major_tag_candidates": target_refs, "new_tags_since_baseline": new_tags, "changed_tags_since_baseline": changed_tags, "refs": refs, **({"error": discovery["error"]} if "error" in discovery else {})}
        report["sources"][family] = {"publisher": family_config.get("publisher", family), "repositories": entries, "repositories_with_unknown_status": sorted(name for name, entry in entries.items() if entry["availability"] == "unknown")}
    canonical = json.dumps(report, sort_keys=True, separators=(",", ":")).encode(); report["snapshot_sha256"] = hashlib.sha256(canonical).hexdigest()
    return report
def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument("--config", default="config/qt-kde-upstream-monitor.json"); parser.add_argument("--output", default="upstream-monitor-report.json"); parser.add_argument("--baseline", default="upstream-monitor-baseline.json"); args = parser.parse_args(argv)
    try:
        config = json.loads(Path(args.config).read_text(encoding="utf-8")); baseline_path = Path(args.baseline)
        baseline = json.loads(baseline_path.read_text(encoding="utf-8")) if baseline_path.exists() else None
        report = poll(config, baseline=baseline); Path(args.output).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print("Observed at: " + report["observed_at"] + " (baseline available: " + str(report["baseline_available"]) + ")")
        for family in ("qt", "kde"):
            data = report["sources"][family]; print(family.upper() + ": " + str(len(data["repositories"])) + " repositories")
            for name, entry in data["repositories"].items(): print(name + ": " + entry["availability"] + "; " + str(entry["tag_count"]) + " tags; " + str(entry["prerelease_count"]) + " prerelease; " + str(len(entry["target_major_tag_candidates"])) + " target-major candidates; " + str(len(entry["new_tags_since_baseline"])) + " new tags")
        print("Snapshot SHA-256: " + report["snapshot_sha256"])
    except (OSError, json.JSONDecodeError, KeyError, TypeError, DiscoveryError) as exc: print("upstream poll failed: " + str(exc), file=sys.stderr); return 2
    return 0
if __name__ == "__main__": raise SystemExit(main())