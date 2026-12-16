#!/usr/bin/env python3
"""Read-only KPort consumer check for a pinned BDFS target-profile contract."""
import argparse
import json
import sys
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--schema", type=Path, required=True)
    parser.add_argument("--profile", type=Path, action="append", required=True)
    args = parser.parse_args()
    try:
        schema = json.loads(args.schema.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        for path in args.profile:
            profile = json.loads(path.read_text(encoding="utf-8"))
            errors = sorted(validator.iter_errors(profile), key=lambda e: list(map(str, e.path)))
            if errors:
                for error in errors:
                    print(f"{path}: {'/'.join(map(str, error.path)) or '$'}: {error.message}", file=sys.stderr)
                return 1
            support = profile["support"]["state"]
            strategy = profile["toolchain"]["strategy"]
            package_review = support in {"supported", "build-tested"} and strategy != "metadata-only"
            decision = "candidate-for-separate-compatibility-review" if package_review else "blocked-unqualified-target"
            print(f"{path}: valid BDFS target profile; KPort package plan={decision}")
        print("Read-only validation only: no package build, install, repository mutation or transaction was performed.")
        return 0
    except (OSError, json.JSONDecodeError, KeyError) as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
