#!/usr/bin/env python3
"""Emit a deterministic, non-executable kernel integration plan from a KPort profile."""
import argparse
import json
import re
import sys
from pathlib import Path

ARCHES = {"x86", "arm", "arm64", "riscv", "loongarch", "powerpc", "s390"}
LANES = {"liqxanmod", "liquorix", "xanmod", "other"}
STATES = {"planning-only", "build-validated", "module-abi-validated", "package-validated",
          "initramfs-tested", "vm-boot-tested", "hardware-tested", "verified-supported",
          "unsupported", "unknown"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(p):
    require(isinstance(p, dict), "profile must be a JSON object")
    for key in ("schema_version", "profile_id", "build_host", "target", "kernel", "toolchain", "qualification"):
        require(key in p, f"missing required profile field: {key}")
    require(p["schema_version"] == "1.0.0", "unsupported schema_version")
    host, target, kernel, toolchain, qualification = (p[k] for k in
        ("build_host", "target", "kernel", "toolchain", "qualification"))
    require(isinstance(host, dict) and host.get("architecture"), "build_host.architecture is required")
    require(isinstance(target, dict), "target must be an object")
    require(isinstance(kernel, dict), "kernel must be an object")
    require(isinstance(toolchain, dict), "toolchain must be an object")
    require(isinstance(qualification, dict), "qualification must be an object")
    for key in ("architecture", "kernel_arch", "package_arch", "target_triple", "abi",
                "endianness", "word_size_bits", "cpu_baseline"):
        require(key in target and target[key] not in (None, ""), f"target.{key} is required")
    require(target["kernel_arch"] in ARCHES, "unsupported target.kernel_arch")
    require(target["word_size_bits"] in (32, 64), "target.word_size_bits must be 32 or 64")
    require(target["endianness"] in ("little", "big"), "target.endianness must be little or big")
    require(isinstance(kernel, dict) and kernel.get("product_lane") in LANES, "invalid kernel.product_lane")
    require(re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", str(kernel.get("source_commit", ""))) is not None,
            "kernel.source_commit must be a full 40- or 64-character commit")
    for key, value in (("config_digest", kernel.get("config_digest")),
                       ("toolchain_digest", toolchain.get("toolchain_digest"))):
        digest = str(value or "").removeprefix("sha256:")
        require(re.fullmatch(r"[0-9a-fA-F]{64}", digest) is not None, f"{key} must be a SHA-256 digest")
    require(qualification.get("state") in STATES, "invalid qualification.state")
    require(isinstance(qualification.get("evidence"), list), "qualification.evidence must be an array")
    if qualification["state"] == "planning-only":
        require(not qualification["evidence"], "planning-only profile cannot claim validation evidence")
    return host, target, kernel, toolchain, qualification


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path, help="kernel target profile JSON")
    args = parser.parse_args()
    try:
        profile = json.loads(args.profile.read_text(encoding="utf-8"))
        host, target, kernel, toolchain, qualification = validate(profile)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"kernel-plan: error: {exc}", file=sys.stderr)
        return 2

    result = {
        "contract_version": "1.0.0",
        "profile_id": profile["profile_id"],
        "mode": "plan-only",
        "build_host": {"architecture": host["architecture"], "os": host.get("os")},
        "target": {key: target[key] for key in
                   ("os", "architecture", "kernel_arch", "package_arch", "target_triple",
                    "abi", "endianness", "word_size_bits", "cpu_baseline")},
        "kernel": {
            "product_lane": kernel["product_lane"],
            "source_repository": kernel.get("source_repository"),
            "source_commit": kernel["source_commit"],
            "config_digest": kernel["config_digest"],
            "kernel_release": kernel.get("kernel_release"),
        },
        "toolchain": {
            "compiler": toolchain.get("compiler"),
            "llvm": toolchain.get("llvm", False),
            "toolchain_digest": toolchain["toolchain_digest"],
        },
        "qualification": {"state": qualification["state"], "evidence": qualification["evidence"]},
        "execution": {
            "status": "not-dispatchable",
            "dispatchable": False,
            "required_lkf_inputs": ["kdir", "arch", "src", "cc-or-llvm"],
            "reason": "This command only emits a target plan; it never invokes LKF or runs Kbuild.",
        },
    }
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
