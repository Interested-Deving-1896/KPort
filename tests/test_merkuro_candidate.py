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

    def test_neon_release_package_is_evidenced_without_overclaiming(self):
        evidence = self.record["neon_package_evidence"]
        self.assertEqual(evidence["channel"], "release")
        self.assertEqual(evidence["ubuntu_base"], "noble")
        self.assertEqual(evidence["binary_package"], "merkuro")
        self.assertEqual(evidence["version"], "26.12.0-0zneon+24.04+noble+release+build65")
        self.assertEqual(evidence["architecture"], "amd64")
        self.assertEqual(evidence["availability"], "confirmed-by-neon-appstream")
        self.assertEqual(len(evidence["desktop_entries"]), 3)
        self.assertEqual(len(evidence["binary_names"]), 3)
        self.assertEqual(self.record["target_architectures"], ["amd64"])
        self.assertEqual(self.record["dependency_mapping"], "neon-binary-present-closure-unverified")

    def test_unverified_source_and_kport_build_cannot_be_promoted(self):
        release = self.record["release"]
        self.assertIsNone(release["sha256"])
        self.assertFalse(release["signature_verified"])
        self.assertEqual(self.record["package_recipe"], "not-created-neon-native-package-already-exists")
        self.assertEqual(self.record["package_build"], "not-run-by-kport-neon-binary-present")
        self.assertEqual(self.record["artifact_state"], "neon-binary-present-bdfs-artifact-not-produced")
        self.assertEqual(self.record["install_remove_upgrade_tests"], "not-run")
        self.assertFalse(self.record["publication_authorized"])

    def test_catalog_is_not_registered(self):
        self.assertEqual(self.record["discover_catalog_state"], "not-registered-in-kport")
        self.assertEqual(self.record["status"], "neon-package-present-kport-admission-pending")
        self.assertEqual(len(self.record["appstream_ids"]), 3)
        self.assertEqual(len(self.record["desktop_ids"]), 3)


if __name__ == "__main__":
    unittest.main()
