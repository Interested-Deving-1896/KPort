"""Fail-closed RISC-V ISA detection regression tests."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DETECTOR = ROOT / "scripts" / "kport" / "kport-detect-cpu.sh"
BUILD_FLAGS = ROOT / "scripts" / "kport" / "kport-build-flags.sh"


class RiscvIsaDetectionTests(unittest.TestCase):
    def detect(self, isa_line=None):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8") as cpuinfo:
            if isa_line is not None:
                cpuinfo.write(isa_line + "\\n")
                cpuinfo.flush()
            env = os.environ.copy()
            env.update({
                "KPORT_UNAME_ARCH": "riscv64",
                "KPORT_CPUINFO_PATH": cpuinfo.name,
                "KPORT_DEVICE_TREE_ROOT": "/nonexistent-kport-test-device-tree",
            })
            result = subprocess.run(
                ["bash", str(DETECTOR), "--json"],
                check=True, capture_output=True, text=True, env=env,
            )
        return json.loads(result.stdout)

    def test_missing_isa_is_unknown(self):
        self.assertEqual(self.detect()["cpu_tier"], "riscv64-unknown")

    def test_rv64gc_is_detected_only_when_all_g_c_extensions_exist(self):
        self.assertEqual(
            self.detect("isa : rv64imafdc_zicsr_zifencei")["cpu_tier"],
            "riscv64-rv64gc",
        )

    def test_full_single_letter_v_extension_selects_vector_tier(self):
        self.assertEqual(
            self.detect("isa : rv64imafdcv_zicsr_zifencei")["cpu_tier"],
            "riscv64-rv64gcv",
        )

    def test_versioned_extension_tokens_are_recognized(self):
        isa = "isa : rv64i2p1_m2p0_a2p1_f2p2_d2p2_c2p0_zicsr2p0_zifencei2p0"
        self.assertEqual(self.detect(isa)["cpu_tier"], "riscv64-rv64gc")

    def test_zve_subset_does_not_claim_full_vector_extension(self):
        isa = "isa : rv64imafdc_zve32x_zicsr_zifencei"
        self.assertEqual(self.detect(isa)["cpu_tier"], "riscv64-rv64gc")

    def test_incomplete_gc_set_is_unknown(self):
        self.assertEqual(
            self.detect("isa : rv64imafc_zicsr")["cpu_tier"],
            "riscv64-unknown",
        )

    def test_wrong_xlen_is_unknown_on_riscv64_host(self):
        self.assertEqual(self.detect("isa : rv32imafdc")["cpu_tier"], "riscv64-unknown")

    def test_native_build_flags_refuse_unknown_riscv_tier(self):
        env = os.environ.copy()
        env.update({
            "CPU_TIER": "riscv64-unknown",
            "GPU_TIER": "gpu-sw",
            "NPU_TIER": "npu-none",
            "KPORT_HARDWARE_CONF": "/nonexistent-kport-test-hardware.conf",
        })
        result = subprocess.run(
            ["bash", str(BUILD_FLAGS), "--json"],
            capture_output=True, text=True, env=env,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("ISA evidence is missing or incomplete", result.stderr)


if __name__ == "__main__":
    unittest.main()
