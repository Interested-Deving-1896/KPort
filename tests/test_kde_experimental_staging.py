import importlib.util
import subprocess
import unittest
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("kde_experimental_staging", ROOT / "lib/build/kde_experimental_staging.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

class ExperimentalKDEStagingTests(unittest.TestCase):
    def test_parses_real_refs_and_pins_object_ids(self):
        sha = "a" * 40
        refs = MODULE.parse_ls_remote(f"{sha}\trefs/heads/kf/7.0\n{sha}\trefs/tags/v7.0.0-alpha1\n")
        self.assertEqual(["alpha", "development-snapshot"], sorted(x["state"] for x in refs))

    def test_empty_remote_is_absent(self):
        runner = Mock(return_value=Mock(stdout=""))
        self.assertEqual("absent", MODULE.discover_origin("https://example.invalid/repo.git", runner)["availability"])

    def test_remote_error_is_unknown_not_absent(self):
        runner = Mock(side_effect=subprocess.CalledProcessError(128, "git"))
        self.assertEqual("unknown", MODULE.discover_origin("https://example.invalid/repo.git", runner)["availability"])

    def test_rejects_non_https_origin(self):
        with self.assertRaises(MODULE.DiscoveryError):
            MODULE.discover_origin("git@example.invalid:repo.git")

    def test_rejects_malformed_or_unpinned_refs(self):
        with self.assertRaises(MODULE.DiscoveryError):
            MODULE.parse_ls_remote("not-a-sha\trefs/heads/main")

    def test_plan_requires_explicit_compatibility_evidence(self):
        sha = "b" * 40
        discovery = {"lane":"experimental-qt7-kde7-kf7","projects":{"qt":{"origin":"https://example.invalid/qt.git","refs":[{"ref":"refs/heads/dev","sha":sha,"state":"development-snapshot"}]}}}
        with self.assertRaises(MODULE.DiscoveryError):
            MODULE.make_plan(discovery, {"projects":{"qt":{"ref":"refs/heads/dev","compatibility":{"verified":True}}}})

    def test_plan_requires_exact_discovered_ref(self):
        discovery = {"lane":"experimental","projects":{"qt":{"origin":"https://example.invalid/qt.git","refs":[]}}}
        with self.assertRaises(MODULE.DiscoveryError):
            MODULE.make_plan(discovery, {"projects":{"qt":{"ref":"refs/heads/main","compatibility":{"verified":True,"evidence":["review-1"]}}}})

    def test_plan_rejects_unknown_upstream_observation(self):
        sha = "d" * 40
        discovery = {"lane":"experimental","projects":{"qt":{"origin":"https://example.invalid/qt.git","availability":"unknown","refs":[{"ref":"refs/heads/dev","sha":sha,"state":"development-snapshot"}]}}}
        selections = {"projects":{"qt":{"ref":"refs/heads/dev","compatibility":{"verified":True,"evidence":["review-1"]}}}}
        with self.assertRaises(MODULE.DiscoveryError):
            MODULE.make_plan(discovery, selections)

    def test_plan_rejects_credentials_in_origin(self):
        sha = "e" * 40
        discovery = {"lane":"experimental","projects":{"qt":{"origin":"https://user:secret@example.invalid/qt.git","availability":"development-snapshot","refs":[{"ref":"refs/heads/dev","sha":sha,"state":"development-snapshot"}]}}}
        selections = {"projects":{"qt":{"ref":"refs/heads/dev","compatibility":{"verified":True,"evidence":["review-1"]}}}}
        with self.assertRaises(MODULE.DiscoveryError):
            MODULE.make_plan(discovery, selections)

    def test_plan_rejects_malformed_pin_and_unstructured_evidence(self):
        discovery = {"lane":"experimental","projects":{"qt":{"origin":"https://example.invalid/qt.git","availability":"development-snapshot","refs":[{"ref":"refs/heads/dev","sha":"not-a-sha","state":"development-snapshot"}]}}}
        selections = {"projects":{"qt":{"ref":"refs/heads/dev","compatibility":{"verified":True,"evidence":"review-1"}}}}
        with self.assertRaises(MODULE.DiscoveryError):
            MODULE.make_plan(discovery, selections)

    def test_catalog_config_expands_full_inventory_and_preserves_metadata(self):
        catalog = {"catalog_sha256":"f"*64,"catalogs":{
            "qt":{"repositories":[{"identifier":"qtbase","origin":"https://code.qt.io/qt/qtbase.git","publisher":"The Qt Project","default_branch":"dev","dependencies":[],"metadata_source":"qt-meta"}]},
            "kde":{"repositories":[{"identifier":"kcoreaddons","origin":"https://invent.kde.org/frameworks/kcoreaddons.git","publisher":"KDE","default_branch":None,"dependencies":["extra-cmake-modules"],"branch_resolution":"kde-repo-metadata-branch-groups","metadata_source":"kde-meta","branch_groups":{"latest-kf6":"kf6"},"dependency_profiles":{"latest-kf6":[{"source":"extra-cmake-modules","project":"extra-cmake-modules","kind":"kde"}]},"third_party_dependencies":[{"source":"cmake","kind":"external-or-unresolved"}]}]}}}
        config = MODULE.config_from_catalog(catalog)
        self.assertEqual({"qt/qtbase","kde/kcoreaddons"}, set(config["projects"]))
        self.assertEqual(["extra-cmake-modules"], config["projects"]["kde/kcoreaddons"]["dependencies"])
        self.assertEqual("provided-by-catalog", config["projects"]["kde/kcoreaddons"]["dependency_resolution"])
        self.assertIsNone(config["projects"]["kde/kcoreaddons"]["default_branch"])
        self.assertEqual("kde-repo-metadata-branch-groups", config["projects"]["kde/kcoreaddons"]["branch_resolution"])
        self.assertEqual({"latest-kf6":"kf6"}, config["projects"]["kde/kcoreaddons"]["branch_groups"])
        self.assertEqual("extra-cmake-modules", config["projects"]["kde/kcoreaddons"]["dependency_profiles"]["latest-kf6"][0]["source"])
        self.assertEqual("cmake", config["projects"]["kde/kcoreaddons"]["third_party_dependencies"][0]["source"])
        self.assertEqual("f"*64, config["catalog_sha256"])
        self.assertEqual("disabled", config["execution"]["build"])

    def test_catalog_config_preserves_unresolved_dependencies(self):
        catalog = {"catalogs":{
            "qt":{"repositories":[{"identifier":"qtbase","origin":"https://code.qt.io/qt/qtbase.git","dependencies":None,"dependency_resolution":"not-provided-by-gitmodules"}]},
            "kde":{"repositories":[{"identifier":"kcoreaddons","origin":"https://invent.kde.org/frameworks/kcoreaddons.git","dependencies":None,"dependency_resolution":"not-collected-from-project-metadata"}]}}}
        config = MODULE.config_from_catalog(catalog)
        self.assertIsNone(config["projects"]["qt/qtbase"]["dependencies"])
        self.assertEqual("not-provided-by-gitmodules", config["projects"]["qt/qtbase"]["dependency_resolution"])
        self.assertIsNone(config["projects"]["kde/kcoreaddons"]["dependencies"])
        self.assertEqual("not-collected-from-project-metadata", config["projects"]["kde/kcoreaddons"]["dependency_resolution"])

    def test_catalog_config_rejects_unsafe_origin_and_bad_dependencies(self):
        catalog = {"catalogs":{"qt":{"repositories":[{"identifier":"qtbase","origin":"https://user:pass@example.invalid/qt.git"}]},"kde":{"repositories":[]}}}
        with self.assertRaises(MODULE.DiscoveryError):
            MODULE.config_from_catalog(catalog)

    def test_plan_is_deterministic_and_non_deploying(self):
        sha = "c" * 40
        discovery = {"lane":"experimental","projects":{"qt":{"origin":"https://example.invalid/qt.git","refs":[{"ref":"refs/tags/v7-alpha","sha":sha,"state":"alpha"}]}}}
        selections = {"projects":{"qt":{"ref":"refs/tags/v7-alpha","compatibility":{"verified":True,"evidence":["compatibility-matrix:test-42"]}}}}
        first = MODULE.make_plan(discovery, selections)
        second = MODULE.make_plan(discovery, selections)
        self.assertEqual(first, second)
        self.assertFalse(first["build_enabled"])
        self.assertFalse(first["staging_enabled"])
        self.assertFalse(first["publication_enabled"])
        self.assertFalse(first["deployment_enabled"])
        self.assertFalse(first["upstream_writes_enabled"])

if __name__ == "__main__":
    unittest.main()
