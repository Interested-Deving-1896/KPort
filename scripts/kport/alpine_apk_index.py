#!/usr/bin/env python3
"""Read-only parser for Alpine Linux APKINDEX metadata.

This module parses plain-text APKINDEX records only. It does not fetch
repositories, verify RSA signatures, inspect .apk archives, resolve
dependencies, install packages, or publish repository metadata.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

_REQUIRED = ("P", "V", "A")
_NAME_RE = re.compile(r"^[A-Za-z0-9+_.-]+$")
_TOKEN_RE = re.compile(r"^[A-Za-z0-9+_.:@%~^<>=!-]+$")
_FIELD_RE = re.compile(r"^([A-Za-z]):(.*)$")
_LIST_FIELDS = {"D": "depends", "p": "provides", "i": "install_if"}
_FIELD_NAMES = {
    "P": "name", "V": "version", "A": "architecture", "T": "description",
    "U": "url", "L": "license", "o": "origin", "m": "maintainer",
    "c": "commit", "t": "build_time", "S": "archive_size",
    "I": "installed_size", "C": "checksum", "D": "depends",
    "p": "provides", "i": "install_if", "k": "provider_priority",
}


class APKIndexError(ValueError):
    """Raised when an APKINDEX entry is malformed or ambiguous."""


def parse_apkindex(text: str) -> list[dict[str, Any]]:
    """Parse APKINDEX text into normalized, explicitly unverified records."""
    if not isinstance(text, str):
        raise APKIndexError("APKINDEX input must be text")

    records: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    current: dict[str, str] = {}

    def finish() -> None:
        if not current:
            return
        missing = [key for key in _REQUIRED if not current.get(key)]
        if missing:
            raise APKIndexError(
                "entry missing required field(s): " + ", ".join(missing)
            )
        name, version, arch = (current[key] for key in _REQUIRED)
        if not _NAME_RE.fullmatch(name):
            raise APKIndexError(f"invalid package name: {name!r}")
        if any(ch.isspace() or ord(ch) < 32 for ch in version):
            raise APKIndexError(f"invalid package version: {version!r}")
        if not _TOKEN_RE.fullmatch(arch):
            raise APKIndexError(f"invalid architecture token: {arch!r}")

        identity = (name, version, arch)
        if identity in seen:
            raise APKIndexError(
                f"duplicate package identity: {name} {version} ({arch})"
            )
        seen.add(identity)

        record: dict[str, Any] = {
            "package_format": "alpine-apk",
            "package_ecosystem": "alpine",
            "name": name,
            "version": version,
            "architecture": arch,
            "signature_status": "not-checked",
            "repository_trust": "unverified",
        }
        for key, value in current.items():
            if key in _REQUIRED:
                continue
            output_key = _FIELD_NAMES.get(key, f"field_{key}")
            if key in _LIST_FIELDS:
                record[output_key] = value.split() if value else []
            else:
                record[output_key] = value
        records.append(record)
        current.clear()

    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            finish()
            continue
        match = _FIELD_RE.fullmatch(line)
        if not match:
            raise APKIndexError(f"line {line_number}: malformed field")
        key, value = match.groups()
        if key in current:
            raise APKIndexError(f"line {line_number}: duplicate field {key!r}")
        if not value and key in _REQUIRED:
            raise APKIndexError(f"line {line_number}: empty required field {key!r}")
        current[key] = value

    finish()
    if not records:
        raise APKIndexError("APKINDEX contains no package records")
    return records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Parse plain-text Alpine APKINDEX metadata (read-only; unverified)."
    )
    parser.add_argument("index", type=Path, help="path to an extracted APKINDEX file")
    args = parser.parse_args(argv)
    try:
        text = args.index.read_text(encoding="utf-8")
        records = parse_apkindex(text)
    except (OSError, UnicodeError, APKIndexError) as exc:
        print(f"alpine-apk-index: error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({
        "schema_version": 1,
        "source": str(args.index),
        "record_count": len(records),
        "records": records,
        "verification": {
            "index_signature": "not-checked",
            "package_checksums": "not-checked",
            "repository_origin": "not-verified",
        },
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
