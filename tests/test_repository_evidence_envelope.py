"""Adversarial tests for the fail-closed evidence envelope gate."""
import unittest
from datetime import datetime, timezone, timedelta
from scripts.repository_evidence_envelope import validate_evidence_envelope

NOW = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
BINDINGS = {
    "endpoint_identity": "https://archive.neon.kde.org",
    "source_origin": "https://archive.neon.kde.org",
    "suite": "noble", "component": "main", "architecture": "amd64",
    "metadata_digest": "sha256:" + "a" * 64, "snapshot_identity": "neon-noble-20261230",
}


def fixture():
    stamp = (NOW - timedelta(minutes=2)).isoformat()
    return {
        "schema_version": "repository-evidence-envelope/v1", "evidence_id": "evidence-001",
        "producer": {"id": "fixture-producer", "version": "1"},
        "verifier_attestation": {
            "verifier_id": "approved-verifier", "verification_result": "valid",
            "trust_policy_id": "test-policy/v1", "trust_anchor_digest": "sha256:" + "b" * 64,
            "attestation_ref": "fixture://attestation/001", "verified_at": stamp,
            "expires_at": (NOW + timedelta(hours=1)).isoformat(),
        },
        "subject": dict(BINDINGS),
        "observation": {"observed_at": stamp, "transport_status": "success",
            "http_status": 200, "metadata_status": "valid", "signature_status": "valid",
            "snapshot_status": "coherent"},
        "provenance": {"source_record": "fixture://source/001", "collection_method": "offline-fixture"},
    }


class EvidenceEnvelopeTests(unittest.TestCase):
    def check(self, item, trusted=("approved-verifier",), bindings=BINDINGS):
        return validate_evidence_envelope(item, expected_bindings=bindings,
            trusted_verifiers=trusted, now=NOW)

    def test_valid_envelope_qualifies_but_never_authorizes_install(self):
        result = self.check(fixture())
        self.assertTrue(result["qualified"])
        self.assertFalse(result["install_authorized"])

    def test_empty_trust_allowlist_fails_closed(self):
        self.assertFalse(self.check(fixture(), trusted=())["qualified"])

    def test_unknown_or_revoked_verifier_fails_closed(self):
        self.assertFalse(self.check(fixture(), trusted=("different-verifier",))["qualified"])

    def test_invalid_verifier_attestation_fails_closed(self):
        item = fixture(); item["verifier_attestation"]["verification_result"] = "invalid"
        self.assertFalse(self.check(item)["qualified"])

    def test_mismatched_architecture_fails_closed(self):
        item = fixture(); item["subject"]["architecture"] = "arm64"
        self.assertFalse(self.check(item)["qualified"])

    def test_mismatched_snapshot_fails_closed(self):
        item = fixture(); item["subject"]["snapshot_identity"] = "other-snapshot"
        self.assertFalse(self.check(item)["qualified"])

    def test_non_hex_metadata_digest_fails_closed(self):
        item = fixture(); item["subject"]["metadata_digest"] = "sha256:" + "g" * 64
        self.assertFalse(self.check(item)["qualified"])

    def test_wrong_length_metadata_digest_fails_closed(self):
        item = fixture(); item["subject"]["metadata_digest"] = "sha256:" + "a" * 63
        self.assertFalse(self.check(item)["qualified"])

    def test_non_hex_trust_anchor_digest_fails_closed(self):
        item = fixture(); item["verifier_attestation"]["trust_anchor_digest"] = "sha256:" + "z" * 64
        self.assertFalse(self.check(item)["qualified"])

    def test_wrong_length_trust_anchor_digest_fails_closed(self):
        item = fixture(); item["verifier_attestation"]["trust_anchor_digest"] = "sha256:" + "b" * 63
        self.assertFalse(self.check(item)["qualified"])

    def test_expired_attestation_fails_closed(self):
        item = fixture(); item["verifier_attestation"]["expires_at"] = (NOW - timedelta(seconds=1)).isoformat()
        self.assertFalse(self.check(item)["qualified"])

    def test_stale_observation_fails_closed(self):
        item = fixture(); item["observation"]["observed_at"] = (NOW - timedelta(hours=2)).isoformat()
        self.assertFalse(self.check(item)["qualified"])

    def test_unavailable_transport_fails_closed(self):
        item = fixture(); item["observation"]["transport_status"] = "timeout"
        self.assertFalse(self.check(item)["qualified"])

    def test_signature_failure_fails_closed(self):
        item = fixture(); item["observation"]["signature_status"] = "invalid"
        self.assertFalse(self.check(item)["qualified"])

    def test_partial_snapshot_fails_closed(self):
        item = fixture(); item["observation"]["snapshot_status"] = "partial"
        self.assertFalse(self.check(item)["qualified"])

    def test_incomplete_expected_bindings_fail_closed(self):
        self.assertFalse(self.check(fixture(), bindings={"architecture": "amd64"})["qualified"])

    def test_non_object_fails_closed(self):
        self.assertFalse(self.check([])["qualified"])

    def test_missing_trusted_time_fails_closed(self):
        result = validate_evidence_envelope(fixture(), expected_bindings=BINDINGS,
            trusted_verifiers=("approved-verifier",))
        self.assertFalse(result["qualified"])
        self.assertIn("trusted current-time", result["reasons"][0])

    def test_naive_or_non_datetime_time_fails_closed(self):
        for value in (NOW.replace(tzinfo=None), "2026-12-30T12:00:00Z"):
            result = validate_evidence_envelope(fixture(), expected_bindings=BINDINGS,
                trusted_verifiers=("approved-verifier",), now=value)
            self.assertFalse(result["qualified"])

    def test_invalid_max_age_fails_closed(self):
        for value in (0, -1, True, 1.5, "3600"):
            result = validate_evidence_envelope(fixture(), expected_bindings=BINDINGS,
                trusted_verifiers=("approved-verifier",), now=NOW, max_age_seconds=value)
            self.assertFalse(result["qualified"])

    def test_string_allowlist_is_not_treated_as_character_collection(self):
        result = self.check(fixture(), trusted="approved-verifier")
        self.assertFalse(result["qualified"])

    def test_empty_or_malformed_producer_and_provenance_fail_closed(self):
        for path, key, value in (
            ("producer", "id", ""), ("producer", "version", None),
            ("provenance", "source_record", ""), ("provenance", "collection_method", None),
        ):
            item = fixture()
            item[path][key] = value
            self.assertFalse(self.check(item)["qualified"])

    def test_boolean_http_status_fails_closed(self):
        item = fixture()
        item["observation"]["http_status"] = True
        self.assertFalse(self.check(item)["qualified"])

    def test_blank_evidence_id_fails_closed(self):
        item = fixture()
        item["evidence_id"] = " "
        self.assertFalse(self.check(item)["qualified"])


if __name__ == "__main__":
    unittest.main()
