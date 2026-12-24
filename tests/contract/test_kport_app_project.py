import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import agnostic_app_project


class KPortProjectPlanTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/agnostic-app-project/projectcenter.json").read_text(encoding="utf-8"))

    def test_projectcenter_package_plan_is_non_publishing(self):
        plan = agnostic_app_project.package_plan(self.data)
        self.assertEqual(plan["mode"], "plan-only")
        self.assertFalse(plan["publish"])
        self.assertFalse(plan["writes_performed"])
        self.assertEqual(plan["license"], "GPL-3.0-only")
        self.assertIn("verify-bdfs-attestation-and-host-evidence", plan["steps"])
        self.assertLess(plan["steps"].index("verify-bdfs-attestation-and-host-evidence"), plan["steps"].index("consume-attested-bdfs-artifacts"))

    def test_rejects_non_sha_revision(self):
        data = copy.deepcopy(self.data)
        data["source"]["revision"] = "main"
        with self.assertRaises(ValueError):
            agnostic_app_project.package_plan(data)

    def test_rejects_invalid_source_urls(self):
        for url in ("https:///missing-host", "https://user:pass@example.org/project"):
            data = copy.deepcopy(self.data)
            data["source"]["repository"] = url
            with self.subTest(url=url), self.assertRaises(ValueError):
                agnostic_app_project.package_plan(data)

    def test_rejects_malformed_nested_metadata(self):
        mutations = (
            lambda d: d.update(name=None),
            lambda d: d.update(build=[]),
            lambda d: d["build"].update(targets="not-an-array"),
            lambda d: d.update(dependencies=["not-an-object"]),
            lambda d: d.update(dependencies=[{"name": [], "kind": "build"}]),
            lambda d: d.update(project_type=[]),
            lambda d: d["build"].update(system=[]),
            lambda d: d.update(dependencies=[{"name": "dep", "kind": []}]),
        )
        for mutate in mutations:
            data = copy.deepcopy(self.data)
            mutate(data)
            with self.subTest(data=data), self.assertRaises(ValueError):
                agnostic_app_project.package_plan(data)


    def test_rejects_non_finite_build_options_and_non_array_outputs(self):
        mutations = (
            lambda d: d["build"].update(options={"not-a-number": float("nan")}),
            lambda d: d["build"].update(options={"infinity": float("inf")}),
            lambda d: d.update(outputs={"kind": "binary"}),
        )
        for mutate in mutations:
            data = copy.deepcopy(self.data)
            mutate(data)
            with self.subTest(data=data), self.assertRaises(ValueError):
                agnostic_app_project.validate_manifest(data)

    def test_rejects_unknown_fields_at_every_contract_level(self):
        mutations = (
            lambda d: d.update(untrusted_command="echo unsafe"),
            lambda d: d["source"].update(extra="value"),
            lambda d: d["license"].update(extra="value"),
            lambda d: d["build"].update(extra="value"),
            lambda d: d.update(dependencies=[{"name": "dep", "kind": "build", "extra": True}]),
            lambda d: d.update(outputs=[{"kind": "binary", "extra": True}]),
            lambda d: d.update(runtime={"extra": True}),
            lambda d: d.update(provenance={"extra": True}),
        )
        for mutate in mutations:
            data = copy.deepcopy(self.data)
            mutate(data)
            with self.subTest(data=data), self.assertRaises(ValueError):
                agnostic_app_project.validate_manifest(data)

    def test_validates_optional_schema_sections(self):
        mutations = (
            lambda d: d.update(platforms=["linux", "linux"]),
            lambda d: d.update(architectures=["amd64", "amd64"]),
            lambda d: d["build"].update(options={"unsafe": None}),
            lambda d: d["source"].update(subdirectory=[]),
            lambda d: d["license"].update(license_files="COPYING"),
            lambda d: d.update(outputs=[{"kind": "unknown"}]),
            lambda d: d.update(runtime={"services": "not-an-array"}),
            lambda d: d.update(provenance={"patches": [1]}),
        )
        for mutate in mutations:
            data = copy.deepcopy(self.data)
            mutate(data)
            with self.subTest(data=data), self.assertRaises(ValueError):
                agnostic_app_project.validate_manifest(data)


if __name__ == "__main__":
    unittest.main()
