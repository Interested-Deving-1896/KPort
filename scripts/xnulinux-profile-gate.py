#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Gate KPort xnulinux builds against a BDFS capability profile."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    from jsonschema import Draft202012Validator, FormatChecker
except ImportError as exc:
    raise SystemExit("jsonschema is required: python3 -m pip install jsonschema") from exc

BUILDABLE_STATES = {"buildable", "boot-tested", "runtime-qualified"}


def validate(schema_path: Path, profile_path: Path, source_revision: str, kernel_release: str) -> list[str]:
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        profile = json.loads(profile_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"cannot read schema/profile JSON: {exc}"]

    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = [
        f"schema:{'/'.join(map(str, error.absolute_path)) or '<root>'}: {error.message}"
        for error in validator.iter_errors(profile)
    ]
    if errors:
        return errors

    if profile["xnulinux"]["source_revision"] != source_revision:
        errors.append("profile source_revision does not match the requested build source")
    if profile["host"]["kernel_release"] != kernel_release:
        errors.append("profile kernel_release does not match the requested target kernel ABI")
    if profile["qualification"]["state"] not in BUILDABLE_STATES:
        errors.append("profile is not build-qualified; candidate and unsupported profiles are rejected")
    if profile["host"].get("kernel_headers") == "unavailable":
        errors.append("matching Linux kernel build headers were not detected")
    if profile["host"].get("page_size_bytes") != profile["xnulinux"]["required_page_size_bytes"]:
        errors.append("host page size does not match the xnulinux build requirement")
    missing_features = sorted(
        set(profile["xnulinux"]["required_cpu_features"]) - set(profile["cpu"]["features"])
    )
    if missing_features:
        errors.append("host is missing required CPU features: " + ", ".join(missing_features))
    if profile["memory"]["total_bytes"] < profile["memory"]["xnu_reserved_bytes"]:
        errors.append("host total memory is below the declared XNU reservation")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", type=Path, required=True, help="BDFS-owned capability schema")
    parser.add_argument("--profile", type=Path, required=True, help="host capability profile")
    parser.add_argument("--source-revision", required=True, help="exact xnulinux source commit to build")
    parser.add_argument("--kernel-release", required=True, help="exact target Linux kernel release")
    args = parser.parse_args()
    failures = validate(args.schema, args.profile, args.source_revision, args.kernel_release)
    if failures:
        for failure in failures:
            print(f"[kport-xnulinux][blocked] {failure}", file=sys.stderr)
        return 1
    print("[kport-xnulinux] build gate passed; this does not assert runtime qualification")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
