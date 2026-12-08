#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exchange static KPort package metadata with a BDFS blended namespace.

This tool never sources pacscripts, executes package hooks, installs packages,
or changes BDFS trust state. Exchange directories must already exist.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCALARS = ("pkgname", "pkgver", "pkgdesc", "url", "KCPU_MIN", "KGPU_MIN", "KNPU_MIN", "KNEON_CHANNEL")
ARRAYS = ("license", "depends", "makedepends", "KUSE")
SAFE_NAME = re.compile(r"^[a-z0-9][a-z0-9+_.-]*$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
GIT_SHA = re.compile(r"^[0-9a-f]{40}$")

BDFS_FILESYSTEMS = {"bdfs_blend", "fuse.fuse-overlayfs"}


def verify_bdfs_mount(namespace_root: Path, mountinfo: Path) -> Path:
    """Require the supplied root to be an actual BDFS filesystem mount."""
    if namespace_root.is_symlink():
        raise ValueError("BDFS namespace root must not be a symlink")
    root = namespace_root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("BDFS namespace root must be a directory")
    try:
        lines = mountinfo.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise ValueError(f"cannot read mount table: {exc}") from exc
    for line in lines:
        if " - " not in line:
            continue
        left, right = line.split(" - ", 1)
        fields, post = left.split(), right.split()
        if len(fields) < 5 or not post:
            continue
        mount_path = fields[4].replace("\\040", " ").replace("\\011", "\\t")
        if Path(mount_path) == root and post[0] in BDFS_FILESYSTEMS:
            return root
    raise ValueError("namespace root is not an active bdfs_blend or fuse.fuse-overlayfs mount")


def parse_pacscript(path: Path) -> dict:
    """Parse only literal metadata assignments; never interpret shell syntax."""
    lines = path.read_text(encoding="utf-8").splitlines()
    result: dict[str, object] = {}
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if not line or line.startswith("#"):
            continue
        scalar = re.fullmatch(r'([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(["\'])(.*?)\2\s*(?:#.*)?', line)
        if scalar and scalar.group(1) in SCALARS:
            key, value = scalar.group(1), scalar.group(3)
            if any(x in value for x in ("$", "`", "\\n", "\\r")):
                raise ValueError(f"{path}: dynamic scalar metadata is not permitted: {key}")
            result[key] = value
            continue
        inline_array = re.fullmatch(r'([A-Za-z_][A-Za-z0-9_]*)\s*=\s*\((.*)\)\s*(?:#.*)?', line)
        if inline_array and inline_array.group(1) in ARRAYS:
            key, payload = inline_array.group(1), inline_array.group(2)
            values = []
            remainder = payload
            while remainder.strip():
                remainder = remainder.lstrip(" \t,")
                if not remainder:
                    break
                match = re.match(r"""(["'])(.*?)\1""", remainder)
                if not match or "$" in match.group(2) or chr(96) in match.group(2):
                    raise ValueError(f"{path}: non-literal inline array entry in {key}")
                values.append(match.group(2))
                remainder = remainder[match.end():]
            result[key] = values
            continue
        array = re.fullmatch(r'([A-Za-z_][A-Za-z0-9_]*)\s*=\s*\(\s*', line)
        if array and array.group(1) in ARRAYS:
            key, values = array.group(1), []
            while i < len(lines):
                item = lines[i].strip()
                i += 1
                if item == ")":
                    break
                if not item or item.startswith("#"):
                    continue
                match = re.fullmatch(r'(["\'])(.*?)\1\s*,?\s*(?:#.*)?', item)
                if not match or any(x in match.group(2) for x in ("$", "`", "\\n", "\\r")):
                    raise ValueError(f"{path}: non-literal array entry in {key}")
                values.append(match.group(2))
            else:
                raise ValueError(f"{path}: unterminated array {key}")
            result[key] = values
            continue
        # Unknown shell statements are deliberately ignored. Known metadata
        # keys in unsupported/dynamic forms fail closed rather than being run.
        key = re.match(r"([A-Za-z_][A-Za-z0-9_]*)\s*=", line)
        if key and key.group(1) in (*SCALARS, *ARRAYS):
            raise ValueError(f"{path}: unsupported or dynamic metadata assignment: {key.group(1)}")

    for required in ("pkgname", "pkgver", "pkgdesc", "url", "license"):
        if not result.get(required):
            raise ValueError(f"{path}: missing required literal metadata: {required}")
    if not SAFE_NAME.fullmatch(str(result["pkgname"])):
        raise ValueError(f"{path}: invalid pkgname")
    if not isinstance(result["license"], list) or not result["license"]:
        raise ValueError(f"{path}: license must be a non-empty literal array")
    return result


def export_catalog(repo_root: Path, namespace_root: Path, confirm: bool, source_revision: str, mountinfo: Path) -> Path:
    if not confirm:
        raise ValueError("writes require --confirm-write")
    namespace_root = verify_bdfs_mount(namespace_root, mountinfo)
    packages = repo_root / "packages"
    if not packages.is_dir():
        raise ValueError("repository has no packages/ directory")
    records = []
    for path in sorted(packages.rglob("*.pacscript")):
        if path.is_symlink():
            raise ValueError(f"refusing symlink: {path}")
        metadata = parse_pacscript(path)
        raw = path.read_bytes()
        records.append({
            "record_type": "kport-package-metadata",
            "trust_state": "quarantined",
            "source_revision": source_revision,
            "package_path": path.relative_to(repo_root).as_posix(),
            "package_sha256": hashlib.sha256(raw).hexdigest(),
            "metadata": metadata,
            "extraction": "static-literal-assignments-only",
        })
    if not records:
        raise ValueError("no package pacscripts found")
    # The commit identity is supplied by the caller so this exporter never
    # shells out to Git or executes repository-provided code.
    envelope = {"schema_version": "1.0", "record_type": "kport-package-catalog",
                "trust_state": "quarantined", "producer": "KPort BDFS bridge",
                "source_revision": source_revision, "records": records}
    target_dir = namespace_root
    for component in ("exchange", "kport", "inbound"):
        target_dir = target_dir / component
        if target_dir.is_symlink():
            raise ValueError("BDFS exchange path must not contain symlinks")
        if not target_dir.is_dir():
            raise ValueError(f"pre-provisioned BDFS exchange directory required: {target_dir}")
    target = target_dir / f"kport-package-catalog-{hashlib.sha256(json.dumps(envelope, sort_keys=True).encode()).hexdigest()[:16]}.json"
    with target.open("x", encoding="utf-8") as stream:
        json.dump(envelope, stream, sort_keys=True, indent=2)
        stream.write("\n")
    return target


def consume_verified(namespace_root: Path, output: Path, mountinfo: Path) -> int:
    namespace_root = verify_bdfs_mount(namespace_root, mountinfo)
    source_dir = namespace_root
    for component in ("exchange", "kport", "outbound"):
        source_dir = source_dir / component
        if source_dir.is_symlink():
            raise ValueError("BDFS exchange path must not contain symlinks")
        if not source_dir.is_dir():
            raise ValueError(f"pre-provisioned BDFS exchange directory required: {source_dir}")
    accepted = []
    for path in sorted(source_dir.glob("*.json")):
        if path.is_symlink():
            raise ValueError(f"refusing symlink: {path}")
        document = json.loads(path.read_text(encoding="utf-8"))
        if document.get("record_type") != "verified-artifact-descriptor":
            continue
        required = ("artifact_id", "sha256", "format", "architecture", "board",
                    "release", "source_revision", "source_tree_digest", "license_status",
                    "producer", "trust_state")
        if any(key not in document for key in required):
            raise ValueError(f"{path}: incomplete BDFS artifact descriptor")
        if not SHA256.fullmatch(str(document["sha256"])):
            raise ValueError(f"{path}: invalid artifact SHA-256")
        if document["trust_state"] != "eligible" or document["license_status"] != "reviewed":
            continue
        accepted.append(document)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        json.dump({"schema_version": "1.0", "consumer": "KPort",
                   "accepted_artifacts": accepted}, stream, sort_keys=True, indent=2)
        stream.write("\n")
    return len(accepted)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    export = sub.add_parser("export-metadata")
    export.add_argument("--repo-root", type=Path, default=Path.cwd())
    export.add_argument("--namespace-root", type=Path, required=True)
    export.add_argument("--mountinfo", type=Path, default=Path("/proc/self/mountinfo"))
    export.add_argument("--confirm-write", action="store_true")
    export.add_argument("--source-revision", required=True, help="full immutable KPort Git commit SHA")
    consume = sub.add_parser("consume-artifacts")
    consume.add_argument("--namespace-root", type=Path, required=True)
    consume.add_argument("--mountinfo", type=Path, default=Path("/proc/self/mountinfo"))
    consume.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "export-metadata":
            print(export_catalog(args.repo_root, args.namespace_root, args.confirm_write, args.source_revision, args.mountinfo))
        else:
            print(f"accepted eligible BDFS artifacts: {consume_verified(args.namespace_root, args.output, args.mountinfo)}")
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"[kport-bdfs][blocked] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
