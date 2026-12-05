import subprocess, unittest
from unittest.mock import Mock
from scripts.poll_qt_kde_upstreams import poll
from lib.build.kde_experimental_staging import DiscoveryError

class UpstreamPollTests(unittest.TestCase):
    def setUp(self):
        self.config = {"poll_interval": "daily", "sources": {
            "qt": {"repositories": [{"name": "qtbase", "origin": "https://code.qt.io/qt/qtbase.git"}]},
            "kde": {"repositories": [{"name": "kcoreaddons", "origin": "https://invent.kde.org/frameworks/kcoreaddons.git"}]}},
            "policy": {"build": False, "publish": False, "deploy": False}}
    def test_polls_both_families_and_pins_refs(self):
        sha = "a" * 40
        runner = Mock(return_value=Mock(stdout=f"{sha}\trefs/tags/v7.0.0-alpha1\n"))
        result = poll(self.config, runner)
        self.assertEqual({"qt", "kde"}, set(result["sources"]))
        self.assertEqual("alpha", result["sources"]["qt"]["repositories"]["qtbase"]["refs"][0]["state"])
        self.assertEqual(sha, result["sources"]["kde"]["repositories"]["kcoreaddons"]["refs"][0]["sha"])
        self.assertEqual(2, runner.call_count)
    def test_transport_error_is_unknown_not_absent(self):
        runner = Mock(side_effect=subprocess.CalledProcessError(128, "git"))
        result = poll(self.config, runner)
        self.assertEqual("unknown", result["sources"]["qt"]["repositories"]["qtbase"]["availability"])
    def test_requires_both_upstream_families(self):
        with self.assertRaises(DiscoveryError): poll({"sources": {"qt": {"repositories": []}}})
    def test_snapshot_hash_is_generated(self):
        runner = Mock(return_value=Mock(stdout=""))
        result = poll(self.config, runner)
        self.assertEqual(64, len(result["snapshot_sha256"]))

if __name__ == "__main__": unittest.main()