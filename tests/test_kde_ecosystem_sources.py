import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts/kport/validate-kde-ecosystem.py"
SPEC = importlib.util.spec_from_file_location("validate_kde_ecosystem", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)
validate = MODULE.validate


class KdeEcosystemRegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = json.loads((ROOT / "config/kde-ecosystem-sources.json").read_text())

    def test_default_registry_is_valid(self):
        self.assertEqual(validate(self.registry), [])

    def test_github_is_not_authoritative_or_writable(self):
        mirror = next(s for s in self.registry["sources"] if s["id"] == "kde-github-mirror")
        self.assertEqual(mirror["role"], "read_only_discovery_mirror")
        self.assertFalse(mirror["write_enabled"])
        self.assertNotIn("source_revision", mirror["authority"])

    def test_bugzilla_owns_bug_identity_but_is_read_only(self):
        bugzilla = next(s for s in self.registry["sources"] if s["id"] == "kde-bugzilla")
        self.assertIn("bug_identity", bugzilla["authority"])
        self.assertEqual(bugzilla["access"], "read_only")
        self.assertFalse(bugzilla["write_enabled"])

    def test_duplicate_source_ids_rejected(self):
        data = json.loads(json.dumps(self.registry))
        data["sources"].append(data["sources"][0])
        self.assertTrue(any("duplicate source id" in e for e in validate(data)))

    def test_invent_cannot_be_downgraded_to_mirror(self):
        data = json.loads(json.dumps(self.registry))
        data["sources"][0]["role"] = "read_only_discovery_mirror"
        self.assertTrue(any("kind/role pairing" in e for e in validate(data)))

    def test_upstream_writes_cannot_be_enabled(self):
        data = json.loads(json.dumps(self.registry))
        data["policy"]["upstream_writes_enabled"] = True
        self.assertTrue(any("policy must remain read-only" in e for e in validate(data)))

    def test_credentials_are_rejected(self):
        data = json.loads(json.dumps(self.registry))
        data["sources"][0]["api_token"] = "not-a-real-token"
        self.assertTrue(any("credential-bearing field" in e for e in validate(data)))

    def test_non_https_endpoints_are_rejected(self):
        data = json.loads(json.dumps(self.registry))
        data["sources"][2]["api_url"] = "http://bugs.kde.org/rest"
        self.assertTrue(any("absolute HTTPS URL" in e for e in validate(data)))

    def test_required_sources_cannot_be_removed(self):
        data = json.loads(json.dumps(self.registry))
        data["sources"] = [s for s in data["sources"] if s["id"] != "kde-bugzilla"]
        self.assertTrue(any("missing required KDE source" in e for e in validate(data)))

    def test_cli_validation(self):
        result = subprocess.run(
            [sys.executable, str(MODULE_PATH)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
