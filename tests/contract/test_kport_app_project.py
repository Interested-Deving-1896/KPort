import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import agnostic_app_project


class KPortProjectPlanTests(unittest.TestCase):
    def test_projectcenter_package_plan_is_non_publishing(self):
        data = json.loads((ROOT / "examples/agnostic-app-project/projectcenter.json").read_text())
        plan = agnostic_app_project.package_plan(data)
        self.assertEqual(plan["mode"], "plan-only")
        self.assertFalse(plan["publish"])
        self.assertFalse(plan["writes_performed"])
        self.assertEqual(plan["license"], "GPL-3.0-only")

    def test_rejects_non_sha_revision(self):
        data = json.loads((ROOT / "examples/agnostic-app-project/projectcenter.json").read_text())
        data["source"]["revision"] = "main"
        with self.assertRaises(ValueError):
            agnostic_app_project.package_plan(data)


if __name__ == "__main__":
    unittest.main()
