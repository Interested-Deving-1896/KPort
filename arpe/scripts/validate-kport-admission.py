#!/usr/bin/env python3
"""Validate a KPort→ARPE admission record without executing package scripts."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

HEX_REVISION = re.compile(r"^(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
PACKAGE = re.compile(r"^[a-z0-9][a-z0-9+._-]{0,127}$")
ARCHES = {"i686", "x86_64", "aarch64", "riscv64"}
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
QUALIFICATIONS = {"declared", "cross_compile_only", "emulated", "native_tested", "hardware_validated"}


def validate(record: object) -> list[str]:
    errors: list[str] = []
    if not isinstance(record, dict):
        return ["admission record must be a JSON object"]
    if record.get("contract_version") != "1.0.0":
        errors.append("contract_version must be 1.0.0")
    pkg = record.get("package")
    if not isinstance(pkg, dict):
        errors.append("package must be an object")
    else:
        if not isinstance(pkg.get("name"), str) or not PACKAGE.fullmatch(pkg["name"]):
            errors.append("package.name must be a valid lowercase package identifier")
        if not isinstance(pkg.get("version"), str) or not pkg["version"]:
            errors.append("package.version is required")
        if not isinstance(pkg.get("category"), str) or not pkg["category"]:
            errors.append("package.category is required")
        path = pkg.get("pacscript_path")
        if not isinstance(path, str) or not path.startswith("packages/") or not path.endswith(".pacscript") or ".." in Path(path).parts:
            errors.append("package.pacscript_path must identify a safe packages/*.pacscript path")
        if not isinstance(pkg.get("pacscript_sha256"), str) or not SHA256.fullmatch(pkg["pacscript_sha256"]):
            errors.append("package.pacscript_sha256 must be lowercase SHA-256 hex")
    source = record.get("source")
    if not isinstance(source, dict):
        errors.append("source must be an object")
    else:
        if source.get("kind") != "git":
            errors.append("only explicit Git sources are supported by this admission contract")
        url = source.get("git_url")
        if not isinstance(url, str):
            errors.append("source.git_url is required")
        else:
            parsed = urlsplit(url)
            if parsed.scheme not in {"https", "ssh"} or not parsed.hostname or parsed.password or (parsed.scheme == "https" and parsed.username) or parsed.query or parsed.fragment:
                errors.append("source.git_url must be credential-free HTTPS or SSH with no query or fragment")
        if not isinstance(source.get("revision"), str) or not HEX_REVISION.fullmatch(source["revision"]):
            errors.append("source.revision must be a full immutable 40- or 64-hex Git object ID")
        subdir = source.get("subdirectory")
        if subdir is not None and (not isinstance(subdir, str) or subdir.startswith("/") or ".." in Path(subdir).parts):
            errors.append("source.subdirectory must be null or a safe relative path")
    target = record.get("target")
    if not isinstance(target, dict):
        errors.append("target must be an object")
    else:
        architecture = target.get("architecture")
        if architecture not in ARCHES:
            errors.append("target.architecture is unsupported or missing")
        for field in ("target_triple", "abi"):
            if not isinstance(target.get(field), str) or not target[field]:
                errors.append(f"target.{field} is required")
        triple = target.get("target_triple")
        if architecture in ARCHES and isinstance(triple, str) and not triple.startswith(architecture + "-"):
            errors.append("target.target_triple prefix does not match target.architecture")
        if target.get("qualification") not in QUALIFICATIONS:
            errors.append("target.qualification is missing or unsupported")
        for field in ("cpu_min", "gpu_min"):
            if field not in target or (target[field] is not None and not isinstance(target[field], str)):
                errors.append(f"target.{field} must be an explicit string or null")
        cpu_min = target.get("cpu_min")
        gpu_min = target.get("gpu_min")
        if architecture in ARCHES and cpu_min is not None and cpu_min not in CPU_TIERS[architecture]:
            errors.append("target.cpu_min is not valid for target.architecture")
        if gpu_min is not None and gpu_min not in GPU_TIERS:
            errors.append("target.gpu_min is unsupported")
        if architecture == "i686" and gpu_min is not None and gpu_min not in {"gpu-sw", "gpu-gl2", "gpu-gl4"}:
            errors.append("target.gpu_min exceeds the supported i686 GPU tier")
    backend = record.get("backend")
    if not isinstance(backend, dict) or backend.get("name") != "pacstall" or not backend.get("version") or backend.get("package_format") != "deb":
        errors.append("only an explicitly versioned Pacstall→deb backend is currently admitted")
    admission = record.get("admission")
    if not isinstance(admission, dict):
        errors.append("admission must be an object")
    else:
        if admission.get("decision") != "admitted":
            errors.append("admission.decision must be admitted")
        if not isinstance(admission.get("policy_revision"), str) or not admission["policy_revision"]:
            errors.append("admission.policy_revision is required")
        evidence = admission.get("evidence")
        if not isinstance(evidence, list) or not evidence or any(not isinstance(x, str) or not x for x in evidence):
            errors.append("admission.evidence must contain at least one non-empty evidence reference")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    try:
        record = json.loads(args.manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"admission: cannot read valid JSON: {exc}", file=sys.stderr)
        return 2
    errors = validate(record)
    if errors:
        for error in errors:
            print(f"admission: {error}", file=sys.stderr)
        return 1
    print("admission: valid KPort→ARPE v1 record (validation only; no execution authority)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
