"""Offline policy tests for the optional LACT package/provider record."""
import copy
import json
import unittest
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "providers/lact/provider.schema.json").read_text(encoding="utf-8"))
RECORD = json.loads((ROOT / "providers/lact/provider.json").read_text(encoding="utf-8"))
VALIDATOR = jsonschema.Draft202012Validator(SCHEMA)


class LactProviderContractTests(unittest.TestCase):
    def test_metadata_record_matches_schema(self):
        VALIDATOR.validate(RECORD)

    def test_provider_is_gpu_only_and_optional(self):
        self.assertEqual(RECORD["domain"], "gpu")
        self.assertEqual(RECORD["integration"]["install_policy"], "explicit-opt-in")
        self.assertFalse(RECORD["integration"]["default_image_inclusion"])
        self.assertFalse(RECORD["integration"]["daemon_enabled_by_default"])

    def test_no_distribution_or_package_claim_is_invented(self):
        self.assertEqual(RECORD["integration"]["supported_distributions"], [])
        self.assertEqual(RECORD["package_qualification"]["recipe_state"], "not-created")
        self.assertEqual(RECORD["package_qualification"]["dependency_state"], "unknown")
        self.assertEqual(RECORD["package_qualification"]["build_state"], "not-run")
        self.assertEqual(RECORD["package_qualification"]["artifact_state"], "not-produced")

    def test_controls_and_hardware_mutation_are_not_authorized(self):
        record = copy.deepcopy(RECORD)
        record["safety"]["write_controls_exposed"] = True
        with self.assertRaises(jsonschema.ValidationError):
            VALIDATOR.validate(record)
        record = copy.deepcopy(RECORD)
        record["safety"]["hardware_mutation_authorized"] = True
        with self.assertRaises(jsonschema.ValidationError):
            VALIDATOR.validate(record)

    def test_cpu_npu_tpu_cannot_be_claimed_as_lact_domains(self):
        record = copy.deepcopy(RECORD)
        record["domain"] = "npu"
        with self.assertRaises(jsonschema.ValidationError):
            VALIDATOR.validate(record)

    def test_pin_is_exact_and_license_is_mit(self):
        self.assertEqual(len(RECORD["source"]["pinned_commit"]), 40)
        self.assertEqual(RECORD["license"]["spdx_id"], "MIT")
        self.assertTrue(RECORD["license"]["attribution_required"])


if __name__ == "__main__":
    unittest.main()
