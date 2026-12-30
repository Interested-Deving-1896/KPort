"""Offline regression tests for KPort repository-health policy."""
import copy
import json
import unittest
from scripts.validate_repository_health_policy import POLICY, validate

class RepositoryHealthPolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = json.loads(POLICY.read_text(encoding="utf-8"))

    def test_committed_policy_is_valid(self):
        self.assertEqual(validate(self.policy), [])

    def test_rejects_stale_cache_authorizing_installs(self):
        policy = copy.deepcopy(self.policy)
        policy["rules"]["cache"]["stale_data_authorizes_install_or_upgrade"] = True
        self.assertIn("stale data must never authorize install or upgrade", validate(policy))

    def test_rejects_arbitrary_mirror_fallback(self):
        policy = copy.deepcopy(self.policy)
        policy["rules"]["fallback"]["automatic_arbitrary_mirror_selection"] = True
        self.assertIn("arbitrary mirror selection must be disabled", validate(policy))

    def test_rejects_signature_bypass(self):
        policy = copy.deepcopy(self.policy)
        policy["rules"]["trust"]["apt_signature_and_hash_checks_may_be_bypassed"] = True
        self.assertIn("APT signature/hash checks must not be bypassed", validate(policy))

    def test_rejects_mutating_package_operations(self):
        policy = copy.deepcopy(self.policy)
        policy["rules"]["mutations"]["apt_refresh"] = True
        self.assertIn("mutations.apt_refresh must remain disabled", validate(policy))

    def test_rejects_non_read_only_retry_method(self):
        policy = copy.deepcopy(self.policy)
        policy["rules"]["retry"]["allowed_methods"].append("POST")
        self.assertIn("retry must be restricted to GET and HEAD", validate(policy))

    def test_rejects_incomplete_observation_binding(self):
        policy = copy.deepcopy(self.policy)
        policy["observation_binding"].remove("architecture")
        self.assertIn("observation_binding is incomplete", validate(policy))

    def test_rejects_incomplete_source_references(self):
        policy = copy.deepcopy(self.policy)
        policy["references"].pop()
        self.assertIn("references must retain all four HTTPS source URLs", validate(policy))

    def test_rejects_non_object_document(self):
        self.assertEqual(validate([]), ["policy must be a JSON object"])

if __name__ == "__main__":
    unittest.main()
