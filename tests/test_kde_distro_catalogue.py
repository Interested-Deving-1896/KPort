#!/usr/bin/env python3
"""Dependency-free structural checks for the review-only KDE target catalogue."""
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "config/schemas/kde-distro-targets.schema.json").read_text())
CATALOGUE = json.loads((ROOT / "config/kde-distro-targets.json").read_text())

class CatalogueTests(unittest.TestCase):
    def test_schema_version_and_manual_review_gate(self):
        self.assertEqual(SCHEMA["properties"]["schema_version"]["const"], "1.0.0")
        self.assertIs(CATALOGUE["source_policy"]["manual_review_required"], True)

    def test_unique_stable_ids(self):
        ids = [item["id"] for item in CATALOGUE["targets"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_seed_targets_remain_unqualified(self):
        expected = {"kde-neon", "kubuntu", "fedora-kde", "opensuse-leap", "opensuse-tumbleweed"}
        items = {item["id"]: item for item in CATALOGUE["targets"]}
        self.assertEqual(set(items), expected)
        for item in items.values():
            self.assertIn(item["qualification_state"], {"discovered", "candidate", "experimental", "supported", "deprecated", "unsupported"})
            self.assertNotEqual(item["qualification_state"], "supported")

    def test_no_architecture_claim_without_evidence(self):
        for item in CATALOGUE["targets"]:
            self.assertEqual(item["architectures"], [])

if __name__ == "__main__":
    unittest.main()
