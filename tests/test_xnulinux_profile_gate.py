# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests for the KPort xnulinux capability build gate."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/xnulinux-profile-gate.py"
SPEC = importlib.util.spec_from_file_location("xnulinux_profile_gate", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class KPortXnuLinuxGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.schema = self.root / "schema.json"
        self.profile = self.root / "profile.json"
        self.schema.write_text(json.dumps({
            "type": "object",
            "required": ["schema_version", "host", "cpu", "memory", "xnulinux", "qualification"],
            "properties": {
                "schema_version": {"const": "1.0.0"},
                "host": {"type": "object"},
                "cpu": {"type": "object"},
                "memory": {"type": "object"},
                "xnulinux": {"type": "object"},
                "qualification": {"type": "object"},
            },
        }), encoding="utf-8")
        self.document = {
            "schema_version": "1.0.0",
            "host": {"kernel_release": "test-kernel", "kernel_headers": "/headers", "page_size_bytes": 4096},
            "cpu": {"architecture": "aarch64", "features": ["FEAT_PAuth"]},
            "memory": {"total_bytes": 17179869184, "xnu_reserved_bytes": 8589934592},
            "xnulinux": {"source_revision": "0123456789abcdef0123456789abcdef01234567", "required_page_size_bytes": 4096, "required_cpu_features": ["FEAT_PAuth"]},
            "qualification": {"state": "buildable"},
        }
        self.write_profile()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write_profile(self) -> None:
        self.profile.write_text(json.dumps(self.document), encoding="utf-8")

    def run_gate(self) -> list[str]:
        return MODULE.validate(self.schema, self.profile, "0123456789abcdef0123456789abcdef01234567", "test-kernel")

    def test_buildable_matching_profile_passes(self) -> None:
        self.assertEqual(self.run_gate(), [])

    def test_candidate_profile_is_rejected(self) -> None:
        self.document["qualification"]["state"] = "candidate"
        self.write_profile()
        self.assertTrue(any("not build-qualified" in item for item in self.run_gate()))

    def test_kernel_abi_mismatch_is_rejected(self) -> None:
        self.assertTrue(any("kernel_release" in item for item in MODULE.validate(
            self.schema, self.profile, "0123456789abcdef0123456789abcdef01234567", "different-kernel"
        )))

    def test_missing_cpu_feature_is_rejected(self) -> None:
        self.document["cpu"]["features"] = []
        self.write_profile()
        self.assertTrue(any("missing required CPU features" in item for item in self.run_gate()))

    def test_non_arm64_architecture_is_rejected(self) -> None:
        self.document["cpu"]["architecture"] = "x86_64"
        self.write_profile()
        self.assertTrue(any("ARM64 only" in item for item in self.run_gate()))

    def test_less_than_reference_memory_is_rejected(self) -> None:
        self.document["memory"]["total_bytes"] = 8 * 1024 ** 3
        self.write_profile()
        self.assertTrue(any("16 GiB" in item for item in self.run_gate()))


if __name__ == "__main__":
    unittest.main()
