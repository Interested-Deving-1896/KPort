#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Create a deterministic, profile-bound xnulinux source bundle (not a binary package)."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import re
import subprocess
import tarfile
from pathlib import Path, PurePosixPath


def create_bundle(source: Path, revision: str, profile_path: Path, output: Path) -> str:
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("source revision must be a full lowercase 40-character Git SHA")
    actual = subprocess.check_output(
        ["git", "-C", str(source), "rev-parse", "HEAD"], text=True
    ).strip()
    if actual != revision:
        raise ValueError("checked-out xnulinux source does not match the requested revision")
    profile_bytes = profile_path.read_bytes()
    profile = json.loads(profile_bytes)
    if profile.get("xnulinux", {}).get("source_revision") != revision:
        raise ValueError("profile source_revision does not match the bundled source")
    profile_digest = hashlib.sha256(profile_bytes).hexdigest()
    provenance = {
        "artifact_type": "xnulinux-source-bundle",
        "source_revision": revision,
        "profile_sha256": profile_digest,
        "kernel_release": profile["host"]["kernel_release"],
        "schema_version": profile["schema_version"],
    }
    raw_tar = subprocess.check_output(
        ["git", "-C", str(source), "archive", "--format=tar", "--prefix=xnulinux/", revision]
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("wb") as stream:
        with gzip.GzipFile(fileobj=stream, mode="wb", filename="", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w", format=tarfile.PAX_FORMAT) as archive:
                with tarfile.open(fileobj=io.BytesIO(raw_tar), mode="r:") as source_archive:
                    for member in source_archive.getmembers():
                        name = PurePosixPath(member.name)
                        if name.is_absolute() or ".." in name.parts:
                            raise ValueError(f"unsafe path in Git archive: {member.name}")
                        member.uid = 0
                        member.gid = 0
                        member.uname = ""
                        member.gname = ""
                        member.mtime = 0
                        extracted = source_archive.extractfile(member) if member.isfile() else None
                        archive.addfile(member, extracted)
                payload = (json.dumps(provenance, sort_keys=True, indent=2) + "\n").encode()
                info = tarfile.TarInfo("xnulinux-build-provenance.json")
                info.size = len(payload)
                info.mode = 0o644
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                info.mtime = 0
                archive.addfile(info, io.BytesIO(payload))
    return hashlib.sha256(output.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        digest = create_bundle(args.source, args.revision, args.profile, args.output)
    except (OSError, ValueError, KeyError, json.JSONDecodeError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"[kport-xnulinux][blocked] {exc}\n")
    print(f"[kport-xnulinux] source bundle SHA-256: {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
