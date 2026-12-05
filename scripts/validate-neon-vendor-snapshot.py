#!/usr/bin/env python3
"""Verify the vendored KDE Neon source snapshot against pinned upstream Git blobs."""
import hashlib
import json
import os
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor/neon-neon-repositories"
MANIFEST = VENDOR / "SOURCE-MANIFEST.json"

def git_blob_sha1(data):
    header = b"blob " + str(len(data)).encode("ascii") + b"\0"
    return hashlib.sha1(header + data).hexdigest()

def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1:
        raise ValueError("unsupported source manifest schema")
    if manifest["source"]["commit"] != "0324e725ec4cab8469a435d00b183dd8d448056a":
        raise ValueError("source revision changed without a reviewed manifest update")

    for entry in manifest["files"]:
        path = VENDOR / entry["path"]
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"missing or non-regular vendored file: {entry['path']}")
        data = path.read_bytes()
        actual = git_blob_sha1(data)
        if actual != entry["upstream_blob_sha"]:
            raise ValueError(f"upstream blob mismatch for {entry['path']}: {actual}")
        mode = stat.S_IMODE(path.stat().st_mode)
        expected_mode = int(entry.get("vendored_mode", "100644"), 8) & 0o777
        if mode != expected_mode:
            raise ValueError(f"unexpected vendored mode for {entry['path']}: {mode:o}")

    for entry in manifest["materialized_symlinks"]:
        path = VENDOR / entry["path"]
        target = VENDOR / "debian/copyright"
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"materialized metadata is missing or still a symlink: {entry['path']}")
        if path.read_bytes() != target.read_bytes():
            raise ValueError(f"materialized symlink content differs from {entry['vendored_content_matches']}")
        mode = stat.S_IMODE(path.stat().st_mode)
        if mode != (int(entry["vendored_mode"], 8) & 0o777):
            raise ValueError(f"unexpected materialized metadata mode: {mode:o}")

    rules = VENDOR / "debian/rules"
    if os.stat(rules).st_mode & 0o111:
        raise ValueError("vendored debian/rules must remain non-executable")
    print(f"Vendored KDE Neon snapshot verified: {len(manifest['files'])} upstream Git blobs; "
          f"{len(manifest['materialized_symlinks'])} documented symlink materialization")

if __name__ == "__main__":
    try:
        main()
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
