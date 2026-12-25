import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "schemas/agnostic-filesystem-composition/v1/filesystem-composition-contract.schema.json"
FIXTURES = ROOT / "tests/fixtures/filesystem-composition"

class FilesystemCompositionContractTests(unittest.TestCase):
    def setUp(self):
        self.schema = json.loads(SCHEMA.read_text(encoding="utf-8"))

    def test_schema_is_versioned_and_fail_closed(self):
        self.assertEqual(self.schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(self.schema["properties"]["engine_id"]["const"], "agnostic-filesystem-composition")
        auth = self.schema["properties"]["authorization"]["properties"]
        self.assertEqual(auth["execution_state"]["const"], "plan-only")
        self.assertIs(auth["mount_authorized"]["const"], False)
        self.assertIs(auth["host_identity_verified"]["const"], False)
        self.assertIs(self.schema["properties"]["policy"]["properties"]["allow_whiteouts"]["const"], False)

    def test_backend_semantics_are_not_conflated(self):
        branches = self.schema["allOf"]
        pkgfs = branches[0]["then"]["properties"]
        mergerfs = branches[1]["then"]["properties"]
        self.assertEqual(pkgfs["mount"]["properties"]["mode"]["const"], "read-only")
        self.assertIs(pkgfs["policy"]["properties"]["allow_write"]["const"], False)
        self.assertEqual(pkgfs["policy"]["properties"]["conflict_policy"]["const"], "first-root-wins")
        self.assertEqual(mergerfs["policy"]["properties"]["conflict_policy"]["const"], "backend-defined")

    def test_fixtures_preserve_source_pins_and_plan_only_state(self):
        for path in sorted(FIXTURES.glob("*.json")):
            with self.subTest(path=path.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(data["contract_version"], "1.0.0")
                self.assertEqual(data["engine_id"], "agnostic-filesystem-composition")
                self.assertEqual(data["authorization"]["execution_state"], "plan-only")
                self.assertFalse(data["authorization"]["mount_authorized"])
                self.assertFalse(data["authorization"]["host_identity_verified"])
                self.assertTrue(all(len(root["sha256"]) == 64 for root in data["input_roots"]))

    def test_pkgfs_fixture_is_immutable(self):
        data = json.loads((FIXTURES / "pkgfs-read-only.json").read_text(encoding="utf-8"))
        self.assertEqual(data["backend"], "pkgfs")
        self.assertTrue(all(root["read_only"] for root in data["input_roots"]))
        self.assertEqual(data["mount"]["mode"], "read-only")
        self.assertFalse(data["policy"]["allow_write"])

    def test_mergerfs_fixture_has_explicit_write_policy(self):
        data = json.loads((FIXTURES / "mergerfs-path-union.json").read_text(encoding="utf-8"))
        self.assertEqual(data["backend"], "mergerfs")
        self.assertTrue(data["policy"]["allow_write"])
        self.assertEqual(data["policy"]["create_policy"], "epmfs")
        self.assertEqual(data["mount"]["namespace"], "disposable-vm")

if __name__ == "__main__":
    unittest.main()
