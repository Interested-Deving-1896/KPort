#!/usr/bin/env python3
"""Schema and policy checks for the review-only KDE target catalogue."""
import json
import pathlib
import unittest
from jsonschema import Draft202012Validator

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "config/schemas/kde-distro-targets.schema.json").read_text())
CATALOGUE = json.loads((ROOT / "config/kde-distro-targets.json").read_text())

class CatalogueTests(unittest.TestCase):
    def test_schema_is_valid_and_catalogue_conforms(self):
        Draft202012Validator.check_schema(SCHEMA)
        Draft202012Validator(SCHEMA, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(CATALOGUE)

    def test_manual_review_gate_and_unique_ids(self):
        self.assertIs(CATALOGUE["source_policy"]["manual_review_required"], True)
        ids = [item["id"] for item in CATALOGUE["targets"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_seed_targets_remain_unqualified(self):
        expected = {"kde-neon", "kubuntu", "fedora-kde", "opensuse-leap", "opensuse-tumbleweed"}
        items = {item["id"]: item for item in CATALOGUE["targets"]}
        self.assertEqual(set(items), expected)
        for item in items.values():
            self.assertNotEqual(item["qualification_state"], "supported")
            self.assertEqual(item["architectures"], [])

if __name__ == "__main__":
    unittest.main()
