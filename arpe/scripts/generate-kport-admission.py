#!/usr/bin/env python3
"""Generate a KPort→ARPE admission record from literal, explicit Pacscript metadata.

This parser never evaluates or sources the Pacscript. It intentionally ignores
Pacstall's `url` and `source[]` fields: those are homepage/archive inputs, not
proof of a Git repository or immutable Git revision.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

SCALAR = re.compile(r"""^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(["'])([^"'\n]*)\2\s*(?:#.*)?$""")
REVISION = re.compile(r"^(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})$")
ARCHITECTURES = ("i686", "x86_64", "aarch64", "riscv64")
QUALIFICATIONS = ("declared", "cross_compile_only", "emulated", "native_tested", "hardware_validated")
CPU_TIERS = {
    "i686": {"i686-baseline", "i686-sse3"},
    "x86_64": {"x86-64-v1", "x86-64-v2", "x86-64-v3", "x86-64-v4"},
    "aarch64": {"aarch64-v8", "aarch64-v8.2", "aarch64-v9", "aarch64-v9.2"},
    "riscv64": {"riscv64-rv64gc", "riscv64-rv64gcv"},
}
GPU_TIERS = {
    "gpu-sw", "gpu-gl2", "gpu-gl4", "gpu-vk12", "gpu-vk13",
    "gpu-mali-g52", "gpu-mali-g610", "gpu-immortalis-g715",
    "gpu-adreno-6xx", "gpu-adreno-7xx", "gpu-img-bxm",
}
DECISIONS = ("admitted", "rejected", "needs_review")


def literal_scalars(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line_number, line in enumerate(text.splitlines(), 1):
        match = SCALAR.match(line)
        if not match:
            continue
        key, _quote, value = match.groups()
        if "$" in value or chr(96) in value or chr(92) in value:
            raise ValueError(f"dynamic shell expansion is unsupported for {key} (line {line_number})")
        if key in values:
            raise ValueError(f"duplicate literal assignment for {key} (line {line_number})")
        values[key] = value
    return values


def generate_record(
    pacscript: Path,
    repo_root: Path,
    architecture: str,
    target_triple: str,
    abi: str,
    qualification: str,
    backend_version: str,
    policy_revision: str,
    decision: str,
    evidence: list[str],
) -> dict:
    root = repo_root.resolve(strict=True)
    if pacscript.is_symlink():
        raise ValueError("Pacscript must not be a symlink")
    path = pacscript.resolve(strict=True)
    if not path.is_file() or not path.is_relative_to(root):
        raise ValueError("Pacscript must be a regular file inside --repo-root")
    relative = path.relative_to(root).as_posix()
    if not relative.startswith("packages/") or not relative.endswith(".pacscript"):
        raise ValueError("Pacscript must be inside packages/ and end in .pacscript")
    values = literal_scalars(path.read_text(encoding="utf-8"))
    for field in ("pkgname", "pkgver", "KCATEGORY", "KPORT_ARPE_GIT_URL", "KPORT_ARPE_GIT_REVISION"):
        if not values.get(field):
            raise ValueError(f"missing explicit literal {field}; no shell evaluation or inference is permitted")
    if values["KCATEGORY"] != path.parent.parent.relative_to(root / "packages").as_posix():
        raise ValueError("KCATEGORY must exactly match the Pacscript category directory")
    if path.parent.name != values["pkgname"] or not (
        path.stem == values["pkgname"] or path.stem.startswith(values["pkgname"] + "-")
    ):
        raise ValueError("Pacscript directory and filename must match pkgname or its explicit slot")
    if not REVISION.fullmatch(values["KPORT_ARPE_GIT_REVISION"]):
        raise ValueError("KPORT_ARPE_GIT_REVISION must be a full 40- or 64-hex Git object ID")
    parsed = urlsplit(values["KPORT_ARPE_GIT_URL"])
    if (parsed.scheme not in ("https", "ssh") or not parsed.hostname or parsed.password
            or (parsed.scheme == "https" and parsed.username) or parsed.query or parsed.fragment):
        raise ValueError("KPORT_ARPE_GIT_URL must be credential-free HTTPS/SSH without query or fragment")
    if architecture not in ARCHITECTURES or qualification not in QUALIFICATIONS:
        raise ValueError("unsupported architecture or qualification")
    if not target_triple.startswith(architecture + "-"):
        raise ValueError("target triple prefix must match the explicit architecture")
    cpu_min = values.get("KCPU_MIN")
    gpu_min = values.get("KGPU_MIN")
    if cpu_min is not None and cpu_min not in CPU_TIERS[architecture]:
        raise ValueError("KCPU_MIN is not valid for the explicit target architecture")
    if gpu_min is not None and gpu_min not in GPU_TIERS:
        raise ValueError("KGPU_MIN is unsupported")
    if architecture == "i686" and gpu_min is not None and gpu_min not in {"gpu-sw", "gpu-gl2", "gpu-gl4"}:
        raise ValueError("KGPU_MIN exceeds the supported i686 GPU tier")
    if decision not in DECISIONS:
        raise ValueError("unsupported admission decision")
    if not target_triple or not abi or not backend_version or not policy_revision or not evidence:
        raise ValueError("target, backend version, policy revision and evidence are explicit required inputs")
    if any(not item.strip() for item in evidence):
        raise ValueError("evidence references must be non-empty")
    raw = path.read_bytes()
    return {
        "contract_version": "1.0.0",
        "package": {
            "name": values["pkgname"],
            "version": values["pkgver"],
            "category": values["KCATEGORY"],
            "pacscript_path": relative,
            "pacscript_sha256": hashlib.sha256(raw).hexdigest(),
        },
        "source": {
            "kind": "git",
            "git_url": values["KPORT_ARPE_GIT_URL"],
            "revision": values["KPORT_ARPE_GIT_REVISION"],
        },
        "target": {
            "architecture": architecture,
            "target_triple": target_triple,
            "abi": abi,
            "cpu_min": values.get("KCPU_MIN"),
            "gpu_min": values.get("KGPU_MIN"),
            "qualification": qualification,
        },
        "backend": {"name": "pacstall", "version": backend_version, "package_format": "deb"},
        "admission": {
            "decision": decision,
            "policy_revision": policy_revision,
            "evidence": sorted(set(evidence)),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--pacscript", type=Path, required=True)
    parser.add_argument("--architecture", choices=ARCHITECTURES, required=True)
    parser.add_argument("--target-triple", required=True)
    parser.add_argument("--abi", required=True)
    parser.add_argument("--qualification", choices=QUALIFICATIONS, required=True)
    parser.add_argument("--backend-version", required=True)
    parser.add_argument("--policy-revision", required=True)
    parser.add_argument("--decision", choices=DECISIONS, default="needs_review")
    parser.add_argument("--evidence", action="append", required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        record = generate_record(args.pacscript, args.repo_root, args.architecture,
                                 args.target_triple, args.abi, args.qualification,
                                 args.backend_version, args.policy_revision, args.decision, args.evidence)
        rendered = json.dumps(record, indent=2, sort_keys=True) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(rendered)
        else:
            sys.stdout.write(rendered)
    except (OSError, ValueError) as exc:
        print(f"admission-generator: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
