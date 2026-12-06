import subprocess, unittest
from unittest.mock import Mock
from scripts.poll_qt_kde_upstreams import poll, is_target_major, catalog_to_config, unknown_repositories
from lib.build.kde_experimental_staging import DiscoveryError


class UpstreamPollTests(unittest.TestCase):
    def setUp(self):
        self.config = {"poll_interval": "daily", "sources": {"qt": {"repositories": [{"name": "qtbase", "origin": "https://code.qt.io/qt/qtbase.git"}]}, "kde": {"repositories": [{"name": "kcoreaddons", "origin": "https://invent.kde.org/frameworks/kcoreaddons.git"}]}}, "policy": {"build": False, "publish": False, "deploy": False}}

    def test_polls_both_families_and_pins_refs(self):
        sha = "a" * 40
        runner = Mock(return_value=Mock(stdout=sha + "\\trefs/tags/v7.0.0-alpha1\\n"))
        result = poll(self.config, runner)
        self.assertEqual({"qt", "kde"}, set(result["sources"]))
        self.assertEqual("alpha", result["sources"]["qt"]["repositories"]["qtbase"]["refs"][0]["state"])
        self.assertEqual(sha, result["sources"]["kde"]["repositories"]["kcoreaddons"]["refs"][0]["sha"])
        self.assertEqual(2, runner.call_count)

    def test_transport_error_is_unknown_not_absent(self):
        result = poll(self.config, Mock(side_effect=subprocess.CalledProcessError(128, "git")))
        self.assertEqual("unknown", result["sources"]["qt"]["repositories"]["qtbase"]["availability"])

    def test_requires_both_upstream_families(self):
        with self.assertRaises(DiscoveryError):
            poll({"sources": {"qt": {"repositories": []}}})

    def test_snapshot_hash_is_generated(self):
        self.assertEqual(64, len(poll(self.config, Mock(return_value=Mock(stdout="")))["snapshot_sha256"]))

    def test_detects_new_tag_after_baseline(self):
        sha = "b" * 40
        output = sha + "\\trefs/tags/v7.0.0-alpha1\\n"
        baseline = {"sources": {"qt": {"repositories": {"qtbase": {"refs": []}}}, "kde": {"repositories": {"kcoreaddons": {"refs": []}}}}}
        result = poll(self.config, Mock(return_value=Mock(stdout=output)), baseline)
        self.assertTrue(result["baseline_available"])
        self.assertEqual(1, len(result["sources"]["qt"]["repositories"]["qtbase"]["new_tags_since_baseline"]))

    def test_catalog_to_config_includes_all_catalog_entries(self):
        catalog = {"catalogs": {"qt": {"repositories": [{"identifier": "qtbase", "origin": "https://code.qt.io/qt/qtbase.git"}, {"identifier": "qtdeclarative", "origin": "https://code.qt.io/qt/qtdeclarative.git"}]}, "kde": {"repositories": [{"identifier": "kcoreaddons", "origin": "https://invent.kde.org/frameworks/kcoreaddons.git"}]}}}
        config = catalog_to_config(catalog)
        self.assertEqual(2, len(config["sources"]["qt"]["repositories"]))
        self.assertEqual(1, len(config["sources"]["kde"]["repositories"]))

    def test_catalog_to_config_rejects_missing_or_non_https_origins(self):
        with self.assertRaises(DiscoveryError):
            catalog_to_config({"catalogs": {"qt": {"repositories": []}, "kde": {"repositories": [{"identifier": "kio", "origin": "https://invent.kde.org/frameworks/kio.git"}]}}})
        with self.assertRaises(DiscoveryError):
            catalog_to_config({"catalogs": {"qt": {"repositories": [{"identifier": "qtbase", "origin": "ssh://code.qt.io/qt/qtbase.git"}]}, "kde": {"repositories": [{"identifier": "kio", "origin": "https://invent.kde.org/frameworks/kio.git"}]}}})

    def test_target_major_tag_candidates(self):
        self.assertTrue(is_target_major("refs/tags/v7.0.0-alpha1"))
        self.assertTrue(is_target_major("refs/tags/7.1.0"))
        self.assertFalse(is_target_major("refs/tags/v6.10.0"))

    def test_incomplete_observation_is_reported_for_baseline_gate(self):
        report = poll(self.config, Mock(side_effect=subprocess.CalledProcessError(128, "git")))
        self.assertEqual({"qt": ["qtbase"], "kde": ["kcoreaddons"]}, unknown_repositories(report))

    def test_complete_observation_has_no_baseline_gate_failures(self):
        report = poll(self.config, Mock(return_value=Mock(stdout="")))
        self.assertEqual({}, unknown_repositories(report))


if __name__ == "__main__":
    unittest.main()
