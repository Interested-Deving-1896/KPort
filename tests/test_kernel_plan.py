#!/usr/bin/env python3
"""Tests for deterministic, fail-closed KPort kernel planning."""
import importlib.util
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "kernel-plan.py"
FIXTURE = ROOT / "tests" / "fixtures" / "kernel-target-profile" / "x86_64.json"
SPEC = importlib.util.spec_from_file_location("kernel_plan", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class KernelPlanTests(unittest.TestCase):
    def setUp(self):
        self.profile = json.loads(FIXTURE.read_text())

    def test_plan_is_deterministic_and_non_dispatchable(self):
        a = subprocess.check_output([sys.executable, str(SCRIPT), str(FIXTURE)], text=True)
        b = subprocess.check_output([sys.executable, str(SCRIPT), str(FIXTURE)], text=True)
        self.assertEqual(a, b)
        plan = json.loads(a)
        self.assertEqual(plan["mode"], "plan-only")
        self.assertFalse(plan["execution"]["dispatchable"])
        self.assertEqual(plan["execution"]["status"], "not-dispatchable")
        self.assertEqual(plan["build_host"]["architecture"], "x86_64")
        self.assertEqual(plan["target"]["architecture"], "x86_64")
        self.assertNotIn("CFLAGS", a)
        self.assertNotIn("march=native", a)

    def test_host_and_target_may_differ_without_inference(self):
        self.profile["build_host"]["architecture"] = "x86_64"
        self.profile["target"]["architecture"] = "aarch64"
        self.profile["target"]["kernel_arch"] = "arm64"
        host, target, *_ = MODULE.validate(self.profile)
        self.assertEqual(host["architecture"], "x86_64")
        self.assertEqual(target["architecture"], "aarch64")

    def test_rejects_unknown_kernel_architecture(self):
        self.profile["target"]["kernel_arch"] = "mystery"
        with self.assertRaises(ValueError):
            MODULE.validate(self.profile)

    def test_rejects_malformed_source_commit(self):
        self.profile["kernel"]["source_commit"] = "main"
        with self.assertRaises(ValueError):
            MODULE.validate(self.profile)

    def test_rejects_bad_digests(self):
        self.profile["toolchain"]["toolchain_digest"] = "not-a-hash"
        with self.assertRaises(ValueError):
            MODULE.validate(self.profile)

    def test_rejects_planning_profile_with_evidence_claim(self):
        self.profile["qualification"]["evidence"] = ["kernel build passed"]
        with self.assertRaises(ValueError):
            MODULE.validate(self.profile)


if __name__ == "__main__":
    unittest.main()
