"""Poll configured upstream Qt and KDE Git refs without modifying upstreams."""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, sys
from pathlib import Path
from typing import Any

# Running this file as a script puts scripts/ on sys.path, not the repository root.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.build.kde_experimental_staging import DiscoveryError, discover_origin

def poll(config: dict[str, Any], runner=None) -> dict[str, Any]:
    sources = config.get("sources")
    if not isinstance(sources, dict) or not {"qt", "kde"}.issubset(sources):
        raise DiscoveryError("sources must define both qt and kde")
    report = {"schema_version": 1, "observed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
              "poll_interval": config.get("poll_interval", "unspecified"), "sources": {},
              "policy": config.get("policy", {}), "scope_note": config.get("scope_note", "")}
    for family in ("qt", "kde"):
        family_config = sources[family]
        repositories = family_config.get("repositories", [])
        if not repositories:
            raise DiscoveryError(f"{family}: no repositories configured")
        entries = {}
        for repository in sorted(repositories, key=lambda item: item["name"]):
            name, origin = repository["name"], repository["origin"]
            discovery = discover_origin(origin) if runner is None else discover_origin(origin, runner)
            refs = discovery.get("refs", [])
            tags = [ref for ref in refs if ref["ref"].startswith("refs/tags/")]
            prereleases = [ref for ref in tags if ref["state"] in ("alpha", "beta", "release-candidate")]
            entries[name] = {"origin": origin, "availability": discovery["availability"],
                "ref_count": len(refs), "tag_count": len(tags), "prerelease_count": len(prereleases),
                "refs": refs, **({"error": discovery["error"]} if "error" in discovery else {})}
        report["sources"][family] = {"publisher": family_config.get("publisher", family),
            "repositories": entries, "repositories_with_unknown_status": sorted(
                name for name, entry in entries.items() if entry["availability"] == "unknown")}
    canonical = json.dumps(report, sort_keys=True, separators=(",", ":")).encode()
    report["snapshot_sha256"] = hashlib.sha256(canonical).hexdigest()
    return report

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="config/qt-kde-upstream-monitor.json")
    parser.add_argument("--output", default="upstream-monitor-report.json")
    args = parser.parse_args(argv)
    try:
        config = json.loads(Path(args.config).read_text(encoding="utf-8"))
        report = poll(config)
        Path(args.output).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Observed at: {report['observed_at']}")
        for family in ("qt", "kde"):
            data = report["sources"][family]
            print(f"{family.upper()}: {len(data['repositories'])} repositories; {len(data['repositories_with_unknown_status'])} unknown")
            for name, entry in data["repositories"].items():
                print(f"  {name}: {entry['availability']}; {entry['tag_count']} tags; {entry['prerelease_count']} prerelease tags")
        print(f"Snapshot SHA-256: {report['snapshot_sha256']}")
    except (OSError, json.JSONDecodeError, KeyError, TypeError, DiscoveryError) as exc:
        print(f"upstream poll failed: {exc}", file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())