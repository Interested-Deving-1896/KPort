#!/usr/bin/env python3
"""Fail-closed read-only BDFS artifact manifest gate; never downloads artifacts."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-schema", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--profile", type=Path, required=True)
    args = parser.parse_args()
    try:
        schema = json.loads(args.manifest_schema.read_text(encoding="utf-8"))
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        profile = json.loads(args.profile.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        errors = list(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(manifest))
        if errors:
            for error in errors:
                print(f"{'/'.join(map(str, error.path)) or '$'}: {error.message}", file=sys.stderr)
            return 1
        digest = hashlib.sha256(args.profile.read_bytes()).hexdigest()
        if manifest["profile"]["profile_id"] != profile["profile_id"]:
            raise ValueError("manifest profile_id does not match supplied profile")
        if manifest["profile"]["schema_version"] != profile["schema_version"]:
            raise ValueError("manifest profile schema version does not match supplied profile")
        if manifest["profile"]["sha256"] != digest:
            raise ValueError("manifest profile SHA-256 does not match exact profile bytes")
        state = manifest["artifact_state"]
        if state != "available":
            print(f"blocked: artifact state is {state}; no package/image planning is allowed", file=sys.stderr)
            return 3
        print("manifest metadata valid; artifact bytes, provenance and target compatibility still require independent verification")
        print("not authorized for package installation, repository activation or image publication")
        return 0
    except (OSError, json.JSONDecodeError, KeyError, ValueError) as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
