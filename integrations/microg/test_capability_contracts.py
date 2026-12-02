"""Structural checks for the platform-neutral MicroG request/result contracts."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).parent


class CapabilityContractTests(unittest.TestCase):
    def load(self, filename):
        with (ROOT / filename).open(encoding="utf-8") as handle:
            return json.load(handle)

    def test_both_schemas_are_valid_json_schema_documents(self):
        for filename in ("capability-request.schema.json", "capability-result.schema.json"):
            with self.subTest(filename=filename):
                schema = self.load(filename)
                self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
                self.assertEqual(schema["type"], "object")
                self.assertFalse(schema["additionalProperties"])

    def test_request_accepts_release_pipeline_entry_points(self):
        schema = self.load("capability-request.schema.json")
        self.assertIn("source", schema["required"])
        self.assertIn("entry_point", schema["required"])
        self.assertIn("targets", schema["required"])
        self.assertIn("authorization", schema["required"])
        authorization = schema["properties"]["authorization"]
        self.assertEqual(set(authorization["required"]), {"admission_evidence_ref", "target_matrix_ref", "release_policy_ref"})
        self.assertIn("release-engine", schema["properties"]["entry_point"]["enum"])
        self.assertIn("release-promotion", schema["properties"]["entry_point"]["enum"])
        self.assertIn("revision", schema["properties"]["source"]["properties"])
        self.assertIn("admission_evidence_ref", schema["properties"]["source"]["properties"])

    def test_target_model_is_not_android_only(self):
        schema = self.load("capability-request.schema.json")
        target = schema["properties"]["targets"]["items"]["properties"]
        self.assertIn("os", target)
        self.assertIn("architecture", target)
        self.assertIn("package_formats", target)
        self.assertIn("android_runtime", target)

    def test_result_has_explicit_compatibility_and_release_states(self):
        schema = self.load("capability-result.schema.json")
        target = schema["properties"]["targets"]["items"]["properties"]
        self.assertEqual(
            set(target["status"]["enum"]),
            {"supported", "partial", "adapter-required", "unsupported", "blocked"},
        )
        self.assertIn("release_action", target)
        self.assertIn("evidence_refs", target)


class BuildToolchainContractTests(unittest.TestCase):
    def load(self, filename):
        with (ROOT / filename).open(encoding="utf-8") as handle:
            return json.load(handle)

    def test_request_can_declare_build_and_compiler_constraints(self):
        schema = self.load("capability-request.schema.json")
        target = schema["properties"]["targets"]["items"]["properties"]
        build = target["build_requirements"]["properties"]
        for field in ("source_language", "language_standard", "build_frontends", "compilers", "runtime_requirements", "require_reproducible_build", "require_offline_build"):
            self.assertIn(field, build)

    def test_result_reports_build_qualification_separately_from_runtime(self):
        schema = self.load("capability-result.schema.json")
        target = schema["properties"]["targets"]["items"]["properties"]
        build = target["build_qualification"]
        self.assertEqual(set(build["properties"]["status"]["enum"]), {"qualified", "partial", "unqualified", "blocked"})
        self.assertIn("frontend_results", build["properties"])
        self.assertIn("compiler_results", build["properties"])
        self.assertIn("reproducible", build["properties"])


if __name__ == "__main__":
    unittest.main()
