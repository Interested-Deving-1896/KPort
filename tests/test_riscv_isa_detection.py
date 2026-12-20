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
                cpuinfo.write(isa_line + "\n")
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

    def test_malformed_empty_isa_tokens_are_unknown(self):
        for isa in ("rv64imafdc_", "rv64imafdc__zicsr"):
            with self.subTest(isa=isa):
                self.assertEqual(self.detect(f"isa : {isa}")["cpu_tier"], "riscv64-unknown")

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

    def test_riscv_cross_toolchain_metadata_is_explicit_and_plan_only(self):
        toolchain = ROOT / "scripts" / "kport" / "kport-toolchain.sh"
        with tempfile.TemporaryDirectory() as directory:
            env = os.environ.copy()
            env["KPORT_TOOLCHAIN_DIR"] = directory
            result = subprocess.run(
                ["bash", str(toolchain), "env", "riscv64"],
                check=True, capture_output=True, text=True, env=env,
            )
            self.assertIn('CROSS_COMPILE="riscv64-linux-gnu-"', result.stdout)
            self.assertIn('CC="riscv64-linux-gnu-gcc"', result.stdout)
            self.assertIn('CARGO_BUILD_TARGET="riscv64gc-unknown-linux-gnu"', result.stdout)
            cmake_file = Path(directory) / "riscv64-linux-gnu.cmake"
            self.assertTrue(cmake_file.is_file())
            cmake = cmake_file.read_text(encoding="utf-8")
            self.assertIn("set(CMAKE_SYSTEM_PROCESSOR riscv64)", cmake)
            self.assertIn('set(CROSS_TRIPLE "riscv64-linux-gnu")', cmake)
            self.assertIn("set(CMAKE_FIND_ROOT_PATH /usr/riscv64-linux-gnu)", cmake)

    def test_riscv_cross_flags_use_target_baseline_not_build_host_native(self):
        env = os.environ.copy()
        env.update({
            "CPU_TIER": "x86-64-v1",
            "GPU_TIER": "gpu-sw",
            "NPU_TIER": "npu-none",
            "KPORT_HARDWARE_CONF": "/nonexistent-kport-test-hardware.conf",
        })
        result = subprocess.run(
            ["bash", str(BUILD_FLAGS), "--cross", "riscv64", "--json"],
            check=True, capture_output=True, text=True, env=env,
        )
        values = json.loads(result.stdout)
        self.assertEqual(values["KPORT_ARCH"], "riscv64")
        self.assertEqual(values["KPORT_CROSS"], "true")
        self.assertEqual(values["KPORT_CROSS_TRIPLE"], "riscv64-linux-gnu")
        self.assertIn("-march=rv64gc", values["KPORT_CFLAGS"])
        self.assertIn("-mabi=lp64d", values["KPORT_CFLAGS"])
        self.assertNotIn("-march=native", values["KPORT_CFLAGS"])

    def test_device_tree_isa_fallback_is_supported(self):
        with tempfile.TemporaryDirectory() as directory:
            dt_root = Path(directory) / "devicetree"
            isa_file = dt_root / "base" / "cpus" / "cpu@0" / "riscv,isa"
            isa_file.parent.mkdir(parents=True)
            isa_file.write_bytes(b"rv64imafdc_zicsr_zifencei\x00")
            with tempfile.NamedTemporaryFile("w", encoding="utf-8") as cpuinfo:
                env = os.environ.copy()
                env.update({
                    "KPORT_UNAME_ARCH": "riscv64",
                    "KPORT_CPUINFO_PATH": cpuinfo.name,
                    "KPORT_DEVICE_TREE_ROOT": str(dt_root),
                })
                result = subprocess.run(
                    ["bash", str(DETECTOR), "--json"],
                    check=True, capture_output=True, text=True, env=env,
                )
            self.assertEqual(json.loads(result.stdout)["cpu_tier"], "riscv64-rv64gc")

    def run_mock_toolchain_check(self, target, reject_abi=False):
        toolchain = ROOT / "scripts" / "kport" / "kport-toolchain.sh"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            bindir = root / "bin"
            toolchain_dir = root / "toolchains"
            bindir.mkdir()
            toolchain_dir.mkdir()
            stub = """#!/bin/sh
if [ "$1" = "--version" ]; then echo 'KPort fixture tool'; exit 0; fi
if [ "$1" = "-dumpmachine" ]; then echo "$KPORT_STUB_TARGET"; exit 0; fi
case "$0" in
  *gcc)
    saw_march=false
    saw_abi=false
    for arg in "$@"; do
      [ "$arg" = "-march=rv64gc" ] && saw_march=true
      [ "$arg" = "-mabi=lp64d" ] && saw_abi=true
    done
    [ "$saw_march" = true ] && [ "$saw_abi" = true ] || exit 2
    [ "${KPORT_STUB_REJECT_ABI:-0}" = 1 ] && exit 3
    ;;
esac
exit 0
"""
            for name in (
                "riscv64-linux-gnu-gcc", "riscv64-linux-gnu-g++",
                "riscv64-linux-gnu-ar", "riscv64-linux-gnu-strip",
                "riscv64-linux-gnu-objcopy", "riscv64-linux-gnu-ranlib",
            ):
                path = bindir / name
                path.write_text(stub, encoding="utf-8")
                path.chmod(0o755)
            rustup = bindir / "rustup"
            rustup.write_text(
                "#!/bin/sh\necho riscv64gc-unknown-linux-gnu\n",
                encoding="utf-8",
            )
            rustup.chmod(0o755)
            (toolchain_dir / "riscv64-linux-gnu.cmake").write_text(
                'set(CMAKE_SYSTEM_PROCESSOR riscv64)\n'
                'set(CROSS_TRIPLE "riscv64-linux-gnu")\n',
                encoding="utf-8",
            )
            env = os.environ.copy()
            env.update({
                "PATH": f"{bindir}:/usr/bin:/bin",
                "KPORT_TOOLCHAIN_DIR": str(toolchain_dir),
                "KPORT_STUB_TARGET": target,
                "KPORT_STUB_REJECT_ABI": "1" if reject_abi else "0",
            })
            return subprocess.run(
                ["bash", str(toolchain), "check", "riscv64"],
                capture_output=True, text=True, env=env,
            )

    def test_toolchain_check_accepts_matching_riscv_target_and_abi(self):
        result = self.run_mock_toolchain_check("riscv64-linux-gnu")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("compiler target triple riscv64-linux-gnu", result.stdout)
        self.assertIn("compiler accepts -march=rv64gc -mabi=lp64d", result.stdout)

    def test_toolchain_check_rejects_mismatched_compiler_target(self):
        result = self.run_mock_toolchain_check("aarch64-linux-gnu")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("MISMATCH: compiler target triple", result.stdout)

    def test_toolchain_check_rejects_compiler_abi_flag_failure(self):
        result = self.run_mock_toolchain_check("riscv64-linux-gnu", reject_abi=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("MISMATCH: compiler rejected KPort RV64GC/LP64D target flags", result.stdout)


if __name__ == "__main__":
    unittest.main()
