import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from artifact_evidence import ArtifactEvidenceError, validate_artifact_inventory


class ArtifactInventoryContractTests(unittest.TestCase):
    def setUp(self):
        self.report = {
            "schema_version": "1.0",
            "source_revision": "15abfe7e77f10557d0f17de0eb7bf92763060bee",
            "manifest_sha256": "a" * 64,
            "artifacts": [{
                "path": "usr/bin/projectcenter",
                "sha256": "b" * 64,
                "size": 1024,
                "file_type": "regular",
                "symlink": False,
                "hardlink_count": 1,
            }],
        }

    def test_accepts_inventory_but_never_authenticates_it(self):
        result = validate_artifact_inventory(self.report)
        self.assertTrue(result["structurally_valid"])
        self.assertFalse(result["signature_verified"])
        self.assertFalse(result["host_identity_verified"])
        self.assertFalse(result["build_eligible"])
        self.assertEqual(result["total_bytes"], 1024)

    def test_rejects_absolute_traversal_and_windows_paths(self):
        for path in ("/etc/passwd", "../escape", "usr/../escape", r"usr\bin\app"):
            report = copy.deepcopy(self.report)
            report["artifacts"][0]["path"] = path
            with self.subTest(path=path), self.assertRaises(ArtifactEvidenceError):
                validate_artifact_inventory(report)

    def test_rejects_duplicate_paths_and_unknown_fields(self):
        report = copy.deepcopy(self.report)
        report["artifacts"].append(copy.deepcopy(report["artifacts"][0]))
        with self.assertRaises(ArtifactEvidenceError):
            validate_artifact_inventory(report)
        report = copy.deepcopy(self.report)
        report["untrusted_command"] = "run me"
        with self.assertRaises(ArtifactEvidenceError):
            validate_artifact_inventory(report)

    def test_rejects_bad_digest_and_source_revision(self):
        for key, value in (("sha256", "xyz"), ("source_revision", "main")):
            report = copy.deepcopy(self.report)
            if key == "sha256":
                report["artifacts"][0][key] = value
            else:
                report[key] = value
            with self.subTest(key=key), self.assertRaises(ArtifactEvidenceError):
                validate_artifact_inventory(report)

    def test_rejects_links_and_special_files(self):
        mutations = (
            lambda a: a.update(symlink=True),
            lambda a: a.update(hardlink_count=2),
            lambda a: a.update(file_type="fifo"),
        )
        for mutate in mutations:
            report = copy.deepcopy(self.report)
            mutate(report["artifacts"][0])
            with self.assertRaises(ArtifactEvidenceError):
                validate_artifact_inventory(report)

    def test_enforces_count_and_total_size_limits(self):
        with self.assertRaises(ArtifactEvidenceError):
            validate_artifact_inventory(self.report, max_artifacts=0)
        with self.assertRaises(ArtifactEvidenceError):
            validate_artifact_inventory(self.report, max_total_bytes=10)

    def test_rejects_boolean_or_negative_sizes(self):
        for size in (True, -1, "1024"):
            report = copy.deepcopy(self.report)
            report["artifacts"][0]["size"] = size
            with self.subTest(size=size), self.assertRaises(ArtifactEvidenceError):
                validate_artifact_inventory(report)


if __name__ == "__main__":
    unittest.main()
