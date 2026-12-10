#!/usr/bin/env python3
"""Build a safe, deterministic polling plan from declarative KPort sources."""
import argparse
import json
from pathlib import Path


def build_plan(config):
    if config.get("schema") != "kport.polling-sources/v1":
        raise ValueError("unsupported polling source schema")
    sources = config.get("sources", [])
    if not isinstance(sources, list):
        raise ValueError("sources must be a list")
    targets = []
    seen = set()
    for item in sources:
        if not isinstance(item, dict):
            raise ValueError("each source must be an object")
        source_id = item.get("id")
        interval = item.get("interval_seconds")
        if not isinstance(source_id, str) or not source_id or source_id in seen:
            raise ValueError("source IDs must be non-empty and unique")
        if not isinstance(interval, int) or isinstance(interval, bool) or interval < 30:
            raise ValueError(f"{source_id}: interval_seconds must be an integer >= 30")
        mode = item.get("mode", "read-only")
        if mode != "read-only":
            raise ValueError(f"{source_id}: only read-only polling is supported")
        domain = item.get("domain", "unspecified")
        if not isinstance(domain, str) or not domain:
            raise ValueError(f"{source_id}: domain must be a non-empty string")
        if item.get("enabled", False) is not True:
            status = "disabled"
        else:
            status = "planned"
        seen.add(source_id)
        targets.append({
            "id": source_id,
            "domain": domain,
            "interval_seconds": interval,
            "status": status,
            "read_only": True,
            "checkpoint_schema": "agnostic-polling-checkpoint/v1",
            "observation_schema": "agnostic-polling-observation/v1",
            "network_io_performed": False,
        })
    return {
        "schema": "kport.polling-plan/v1",
        "engine": "agnostic-polling",
        "mode": "plan-only",
        "targets": sorted(targets, key=lambda target: target["id"]),
        "network_io_performed": False,
        "host_mutations_performed": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).parents[2] / "config/polling-sources.json")
    args = parser.parse_args()
    print(json.dumps(build_plan(json.loads(args.config.read_text())), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
