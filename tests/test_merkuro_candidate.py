import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / "config" / "package-candidates" / "merkuro-26.12.0.json"


class MerkuroPackageCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads(CANDIDATE.read_text(encoding="utf-8"))

    def test_release_and_upstream_identity(self):
        self.assertEqual(self.record["package"]["name"], "merkuro")
        self.assertEqual(self.record["release"]["version"], "26.12.0")
        self.assertTrue(self.record["package"]["upstream_project"].startswith("https://invent.kde.org/"))
        self.assertIn("merkuro-26.12.0.tar.xz", self.record["release"]["source_url"])

    def test_unverified_source_cannot_be_promoted(self):
        release = self.record["release"]
        self.assertIsNone(release["sha256"])
        self.assertFalse(release["signature_verified"])
        self.assertEqual(self.record["package_recipe"], "not-created")
        self.assertEqual(self.record["package_build"], "not-run")
        self.assertEqual(self.record["artifact_state"], "not-produced")
        self.assertFalse(self.record["publication_authorized"])

    def test_target_dependency_and_architecture_are_unresolved(self):
        self.assertEqual(self.record["dependency_mapping"], "unresolved-for-target-neon")
        self.assertEqual(self.record["target_architectures"], [])
        self.assertEqual(self.record["install_remove_upgrade_tests"], "not-run")

    def test_catalog_is_not_registered(self):
        self.assertEqual(self.record["discover_catalog_state"], "not-registered")
        self.assertEqual(self.record["status"], "candidate-not-installable")
        self.assertEqual(len(self.record["appstream_ids"]), 3)
        self.assertEqual(len(self.record["desktop_ids"]), 3)


if __name__ == "__main__":
    unittest.main()
