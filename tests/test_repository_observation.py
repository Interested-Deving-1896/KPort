"""Deterministic adversarial tests for the offline KPort observation classifier."""
import copy
import unittest

from scripts.repository_observation import classify_observation

VALID = {
    "endpoint_identity": "https://archive.neon.kde.org",
    "source_origin": "https://archive.neon.kde.org",
    "suite": "noble",
    "component": "main",
    "architecture": "amd64",
    "metadata_digest": "sha256:" + "a" * 64,
    "observed_at": "2026-12-29T18:00:00-07:00",
    "observed_age_seconds": 30,
    "transport_status": "success",
    "http_status": 200,
    "metadata_status": "valid",
    "snapshot_status": "coherent",
    "signature_status": "valid",
    "package_status": "present",
}


class RepositoryObservationTests(unittest.TestCase):
    def test_valid_observation_is_qualified_but_never_authorizes_install(self):
        result = classify_observation(VALID)
        self.assertEqual(result["health_state"], "healthy")
        self.assertTrue(result["evidence_qualified"])
        self.assertFalse(result["install_authorized"])

    def test_transport_timeout_is_not_package_absence(self):
        item = copy.deepcopy(VALID)
        item.update(transport_status="timeout", package_status="absent")
        result = classify_observation(item)
        self.assertEqual(result["health_state"], "unavailable")
        self.assertEqual(result["package_presence"], "unknown")

    def test_http_error_is_unavailable(self):
        item = copy.deepcopy(VALID)
        item["http_status"] = 502
        self.assertEqual(classify_observation(item)["health_state"], "unavailable")

    def test_signature_failure_is_untrusted(self):
        item = copy.deepcopy(VALID)
        item["signature_status"] = "invalid"
        self.assertEqual(classify_observation(item)["health_state"], "untrusted")

    def test_digest_mismatch_is_untrusted(self):
        item = copy.deepcopy(VALID)
        item["metadata_status"] = "digest_mismatch"
        self.assertEqual(classify_observation(item)["health_state"], "untrusted")

    def test_unverified_signature_is_not_qualified(self):
        item = copy.deepcopy(VALID)
        item["signature_status"] = "unverified"
        self.assertFalse(classify_observation(item)["evidence_qualified"])

    def test_partial_snapshot_is_inconsistent(self):
        item = copy.deepcopy(VALID)
        item["snapshot_status"] = "partial"
        self.assertEqual(classify_observation(item)["health_state"], "inconsistent")

    def test_stale_observation_cannot_claim_package_absence(self):
        item = copy.deepcopy(VALID)
        item.update(observed_age_seconds=3601, package_status="absent")
        result = classify_observation(item)
        self.assertEqual(result["health_state"], "stale")
        self.assertEqual(result["package_presence"], "unknown")

    def test_missing_architecture_binding_fails_closed(self):
        item = copy.deepcopy(VALID)
        del item["architecture"]
        self.assertEqual(classify_observation(item)["health_state"], "inconsistent")

    def test_invalid_age_fails_closed(self):
        item = copy.deepcopy(VALID)
        item["observed_age_seconds"] = -1
        self.assertEqual(classify_observation(item)["health_state"], "inconsistent")

    def test_unknown_package_state_fails_closed(self):
        item = copy.deepcopy(VALID)
        item["package_status"] = "maybe"
        self.assertEqual(classify_observation(item)["health_state"], "inconsistent")

    def test_non_object_fails_closed(self):
        self.assertEqual(classify_observation([])["health_state"], "inconsistent")


if __name__ == "__main__":
    unittest.main()
