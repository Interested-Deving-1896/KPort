#!/usr/bin/env python3
"""Offline, dependency-free checks for KPort kernel target profile fixtures."""
import copy
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "kernel-target-profile"
EXPECTED = {
    "x86_64.json": ("x86", "amd64", 64),
    "i386.json": ("x86", "i386", 32),
    "arm64.json": ("arm64", "arm64", 64),
    "riscv64.json": ("riscv", "riscv64", 64),
}


def load_profile(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def validate_profile(profile):
    """Validate safety-critical invariants independently of JSON Schema tooling."""
    required = {"schema_version", "profile_id", "build_host", "target", "kernel", "toolchain", "qualification"}
    if not isinstance(profile, dict) or set(profile) != required | ({"capabilities"} if "capabilities" in profile else set()):
        return False
    target = profile["target"]
    kernel = profile["kernel"]
    toolchain = profile["toolchain"]
    qualification = profile["qualification"]
    if profile["schema_version"] != "1.0.0":
        return False
    if not isinstance(profile["build_host"], dict) or not {"os", "architecture"} <= profile["build_host"].keys():
        return False
    if not isinstance(target, dict) or not {"os", "architecture", "kernel_arch", "package_arch", "target_triple", "abi", "endianness", "word_size_bits", "cpu_baseline"} <= target.keys():
        return False
    if target["kernel_arch"] not in {"x86", "arm", "arm64", "riscv", "loongarch", "powerpc", "s390", "unknown"}:
        return False
    if target["word_size_bits"] not in {32, 64, "unknown"}:
        return False
    if kernel.get("product_lane") not in {"liqxanmod", "liquorix", "xanmod", "other"}:
        return False
    if not isinstance(kernel.get("source_commit"), str) or len(kernel["source_commit"]) not in {40, 64}:
        return False
    if not isinstance(kernel.get("config_digest"), str) or len(kernel["config_digest"].removeprefix("sha256:")) != 64:
        return False
    if not isinstance(toolchain.get("toolchain_digest"), str) or len(toolchain["toolchain_digest"].removeprefix("sha256:")) != 64:
        return False
    if qualification.get("state") not in {"planning-only", "build-validated", "module-abi-validated", "package-validated", "initramfs-tested", "vm-boot-tested", "hardware-tested", "verified-supported", "unsupported", "unknown"}:
        return False
    if qualification.get("state") == "planning-only" and qualification.get("evidence") != []:
        return False
    for capability in profile.get("capabilities", []):
        if capability.get("state") == "verified-supported" and not capability.get("evidence"):
            return False
    return True


class KernelTargetProfileTests(unittest.TestCase):
    def test_all_architecture_fixtures_are_valid(self):
        self.assertEqual(set(EXPECTED), {p.name for p in FIXTURES.glob("*.json")})
        for name, expected in EXPECTED.items():
            with self.subTest(profile=name):
                profile = load_profile(name)
                self.assertTrue(validate_profile(profile))
                target = profile["target"]
                self.assertEqual((target["kernel_arch"], target["package_arch"], target["word_size_bits"]), expected)
                self.assertEqual(profile["qualification"]["state"], "planning-only")

    def test_host_and_target_are_independent_records(self):
        profile = load_profile("arm64.json")
        self.assertEqual(profile["build_host"]["architecture"], "x86_64")
        self.assertEqual(profile["target"]["architecture"], "aarch64")
        self.assertTrue(validate_profile(profile))

    def test_rejects_missing_target_architecture(self):
        profile = load_profile("x86_64.json")
        del profile["target"]["kernel_arch"]
        self.assertFalse(validate_profile(profile))

    def test_rejects_unknown_product_lane(self):
        profile = load_profile("x86_64.json")
        profile["kernel"]["product_lane"] = "unverified-fallback"
        self.assertFalse(validate_profile(profile))

    def test_rejects_planning_claim_with_build_evidence(self):
        profile = load_profile("x86_64.json")
        profile["qualification"]["evidence"] = ["build succeeded"]
        self.assertFalse(validate_profile(profile))

    def test_rejects_unproven_verified_capability(self):
        profile = load_profile("x86_64.json")
        profile["capabilities"] = [{
            "component": "gpu", "feature": "example", "state": "verified-supported", "evidence": None
        }]
        self.assertFalse(validate_profile(profile))


if __name__ == "__main__":
    unittest.main()
