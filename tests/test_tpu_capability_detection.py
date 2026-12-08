import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts/kport/kport-detect-tpu.py"
SPEC = importlib.util.spec_from_file_location("kport_detect_tpu", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

class TpuCapabilityDetectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_empty_host_is_unknown(self):
        result = MODULE.detect(self.root, {})
        self.assertEqual(result["overall_state"], "unknown")
        self.assertEqual(result["capabilities"], [])
        self.assertTrue(result["read_only"])

    def test_edge_tpu_device_node_is_observed(self):
        device = self.root / "dev/apex_0"
        device.parent.mkdir(parents=True)
        device.touch()
        edge = MODULE.detect(self.root, {})["capabilities"][0]
        self.assertEqual(edge["family"], "coral-edge-tpu")
        self.assertEqual(edge["state"], "device_observed")
        self.assertTrue(edge["device_observed"])
        self.assertEqual(edge["qualification"], "unvalidated")

    def test_edge_runtime_without_device_is_not_hardware_proof(self):
        library = self.root / "usr/lib/libedgetpu.so.1"
        library.parent.mkdir(parents=True)
        library.touch()
        edge = MODULE.detect(self.root, {})["capabilities"][0]
        self.assertEqual(edge["state"], "runtime_present")
        self.assertFalse(edge["device_observed"])

    def test_cloud_environment_without_runtime_is_declaration_only(self):
        cloud = MODULE.detect(self.root, {"TPU_NAME": "test-tpu", "TPU_ZONE": "zone"})["capabilities"][0]
        self.assertEqual(cloud["family"], "cloud-tpu")
        self.assertEqual(cloud["state"], "environment_declared")
        self.assertFalse(cloud["runtime_present"])
        self.assertFalse(cloud["device_observed"])
        self.assertEqual(cloud["environment_keys"], ["TPU_NAME", "TPU_ZONE"])

    def test_cloud_runtime_and_environment_are_separate_evidence(self):
        library = self.root / "usr/local/lib/libtpu.so"
        library.parent.mkdir(parents=True)
        library.touch()
        cloud = MODULE.detect(self.root, {"TPU_ACCELERATOR_TYPE": "v5e"})["capabilities"][0]
        self.assertEqual(cloud["state"], "runtime_and_environment_present")
        self.assertTrue(cloud["runtime_present"])
        self.assertFalse(cloud["device_observed"])

    def test_edge_pci_vendor_is_recorded(self):
        vendor = self.root / "sys/bus/pci/devices/0000:01:00.0/vendor"
        vendor.parent.mkdir(parents=True)
        vendor.write_text("0x1ac1\n", encoding="ascii")
        edge = MODULE.detect(self.root, {})["capabilities"][0]
        self.assertEqual(edge["state"], "device_observed")

    def test_framework_inventory_reports_metadata_without_importing_packages(self):
        from unittest.mock import patch
        def version(name):
            versions = {"jax": "0.5.0", "jaxlib": "0.5.0", "torch-xla": "2.5.0"}
            if name not in versions:
                raise MODULE.importlib.metadata.PackageNotFoundError(name)
            return versions[name]
        with patch.object(MODULE.importlib.metadata, "version", side_effect=version):
            inventory = MODULE.detect(self.root, {})["framework_inventory"]
        self.assertEqual([item["distribution"] for item in inventory], ["jax", "jaxlib", "torch-xla"])
        self.assertTrue(all(item["version"] for item in inventory))

    def test_results_are_deterministic(self):
        first = MODULE.detect(self.root, {"TPU_ZONE": "z", "TPU_NAME": "n"})
        second = MODULE.detect(self.root, {"TPU_NAME": "n", "TPU_ZONE": "z"})
        self.assertEqual(first, second)

class TpuOrchestratorContractTests(unittest.TestCase):
    def test_orchestrator_exposes_tpu_json_without_enabling_a_tpu_use_flag(self):
        orchestrator = (SCRIPT.parent / "kport-detect.sh").read_text(encoding="utf-8")
        self.assertIn('"tpu": %s', orchestrator)
        self.assertIn('"$TPU_JSON"', orchestrator)
        self.assertIn('kport-detect-tpu.py', orchestrator)
        self.assertNotIn('USE_TPU=', orchestrator)

    def test_hardware_template_has_explicit_tpu_evidence_fields(self):
        template = SCRIPT.parents[2] / "config/hardware.conf.tpl"
        content = template.read_text(encoding="utf-8")
        for field in ("TPU_STATE", "TPU_EDGE_TPU_STATE", "TPU_CLOUD_TPU_STATE", "TPU_RUNTIME_FLAGS"):
            self.assertIn(field + '=\"{{' + field + '}}\"', content)

if __name__ == "__main__":
    unittest.main()
