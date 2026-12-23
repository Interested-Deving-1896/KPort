"""Translate a validated shared project manifest into a KPort package plan.

No package recipe is written and no repository is published by this command.
"""
import argparse
import json
import re
import sys
from pathlib import Path


def package_plan(manifest):
    required = ("project_id", "name", "version", "source", "license", "build")
    missing = [key for key in required if key not in manifest]
    if missing:
        raise ValueError("missing fields: " + ", ".join(missing))
    if not re.fullmatch(r"[0-9a-f]{40}", manifest["source"].get("revision", "")):
        raise ValueError("source revision must be a full commit SHA")
    if not manifest["license"].get("expression"):
        raise ValueError("license expression is required")
    dependencies = manifest.get("dependencies", [])
    if not isinstance(dependencies, list):
        raise ValueError("dependencies must be an array")
    return {
        "mode": "plan-only",
        "package_id": manifest["project_id"],
        "version": manifest["version"],
        "source": manifest["source"],
        "license": manifest["license"]["expression"],
        "build_backend": manifest["build"].get("adapter") or manifest["build"]["system"],
        "dependency_mapping": sorted(dependencies, key=lambda d: (d["kind"], d["name"])),
        "steps": ["resolve-kport-dependency-versions", "consume-attested-bdfs-artifacts",
                  "generate-reviewable-pacscript", "build-package-in-disposable-root",
                  "test-install-and-removal", "validate-repository-metadata"],
        "publish": False,
        "writes_performed": False
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    args = parser.parse_args(argv)
    try:
        data = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        print(json.dumps(package_plan(data), indent=2, sort_keys=True))
    except (OSError, json.JSONDecodeError, ValueError, KeyError) as exc:
        print("kport-app-project: " + str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
