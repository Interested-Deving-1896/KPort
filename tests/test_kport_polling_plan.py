import json
import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts/kport/kport-polling-plan.py"
spec = importlib.util.spec_from_file_location("kport_polling_plan", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class PollingPlanTests(unittest.TestCase):
    def test_default_config_is_plan_only_and_sorted(self):
        config = json.loads((SCRIPT.parents[2] / "config/polling-sources.json").read_text())
        plan = module.build_plan(config)
        self.assertFalse(plan["network_io_performed"])
        self.assertFalse(plan["host_mutations_performed"])
        self.assertEqual([x["id"] for x in plan["targets"]], sorted(x["id"] for x in plan["targets"]))
        self.assertTrue(all(x["status"] == "disabled" for x in plan["targets"]))

    def test_duplicate_ids_rejected(self):
        cfg = {"schema": "kport.polling-sources/v1", "sources": [
            {"id": "x", "interval_seconds": 60}, {"id": "x", "interval_seconds": 60}]}
        with self.assertRaises(ValueError):
            module.build_plan(cfg)

    def test_unsafe_mode_rejected_even_when_disabled(self):
        cfg = {"schema": "kport.polling-sources/v1", "sources": [
            {"id": "x", "interval_seconds": 60, "enabled": False, "mode": "write"}]}
        with self.assertRaises(ValueError):
            module.build_plan(cfg)

    def test_malformed_source_collection_rejected(self):
        with self.assertRaises(ValueError):
            module.build_plan({"schema": "kport.polling-sources/v1", "sources": {}})
        with self.assertRaises(ValueError):
            module.build_plan({"schema": "kport.polling-sources/v1", "sources": ["not-an-object"]})

    def test_plan_advertises_shared_contracts(self):
        cfg = {"schema": "kport.polling-sources/v1", "sources": [
            {"id": "x", "domain": "hardware", "interval_seconds": 60, "enabled": False}]}
        target = module.build_plan(cfg)["targets"][0]
        self.assertTrue(target["read_only"])
        self.assertEqual(target["checkpoint_schema"], "agnostic-polling-checkpoint/v1")
        self.assertEqual(target["observation_schema"], "agnostic-polling-observation/v1")


if __name__ == "__main__":
    unittest.main()
