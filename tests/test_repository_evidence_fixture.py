"""Tests for the fixture-only offline evidence-envelope builder."""
import hashlib
import unittest
from datetime import datetime, timedelta, timezone

from scripts.repository_evidence_fixture import build_offline_fixture_envelope
from scripts.repository_evidence_envelope import validate_evidence_envelope


NOW = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
METADATA = b"fixture Release metadata\n"
SUBJECT = {
    "endpoint_identity": "https://archive.neon.kde.org",
    "source_origin": "https://archive.neon.kde.org",
    "suite": "noble",
    "component": "main",
    "architecture": "amd64",
    "snapshot_identity": "fixture-neon-noble-001",
}


def fixture_inputs():
    stamp = (NOW - timedelta(minutes=1)).isoformat()
    return {
        "metadata_bytes": METADATA,
        "subject": SUBJECT,
        "observation": {
            "observed_at": stamp,
            "transport_status": "success",
            "http_status": 200,
            "metadata_status": "valid",
            "signature_status": "valid",
            "snapshot_status": "coherent",
        },
        "verifier_attestation": {
            "verifier_id": "fixture-verifier",
            "verification_result": "valid",
            "trust_policy_id": "fixture-policy/v1",
            "trust_anchor_digest": "sha256:" + "b" * 64,
            "attestation_ref": "fixture://attestation/001",
            "verified_at": stamp,
            "expires_at": (NOW + timedelta(hours=1)).isoformat(),
        },
        "evidence_id": "fixture-evidence-001",
        "source_record": "fixture://source/001",
    }


class OfflineEvidenceFixtureTests(unittest.TestCase):
    def build(self, **overrides):
        values = fixture_inputs()
        values.update(overrides)
        return build_offline_fixture_envelope(**values)

    def test_digest_is_computed_from_exact_fixture_bytes(self):
        envelope = self.build()
        expected = "sha256:" + hashlib.sha256(METADATA).hexdigest()
        self.assertEqual(envelope["subject"]["metadata_digest"], expected)

    def test_fixture_envelope_passes_structural_gate_but_never_authorizes_install(self):
        envelope = self.build()
        expected = dict(SUBJECT)
        expected["metadata_digest"] = envelope["subject"]["metadata_digest"]
        result = validate_evidence_envelope(
            envelope,
            expected_bindings=expected,
            trusted_verifiers=("fixture-verifier",),
            now=NOW,
        )
        self.assertTrue(result["qualified"])
        self.assertFalse(result["install_authorized"])
        self.assertEqual(envelope["provenance"]["collection_method"], "offline-fixture")

    def test_external_source_record_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "fixture://"):
            self.build(source_record="https://archive.neon.kde.org/Release")

    def test_non_string_source_record_is_rejected_cleanly(self):
        for value in (None, 7, [], {}):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "source_record"):
                    self.build(source_record=value)

    def test_empty_fixture_source_reference_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "non-empty fixture reference"):
            self.build(source_record="fixture://")

    def test_external_attestation_reference_is_rejected(self):
        attestation = dict(fixture_inputs()["verifier_attestation"])
        attestation["attestation_ref"] = "https://example.invalid/attestation"
        with self.assertRaisesRegex(ValueError, "fixture://"):
            self.build(verifier_attestation=attestation)

    def test_empty_attestation_fixture_reference_is_rejected(self):
        attestation = dict(fixture_inputs()["verifier_attestation"])
        attestation["attestation_ref"] = "fixture://"
        with self.assertRaisesRegex(ValueError, "non-empty fixture reference"):
            self.build(verifier_attestation=attestation)

    def test_non_fixture_verifier_is_rejected(self):
        attestation = dict(fixture_inputs()["verifier_attestation"])
        attestation["verifier_id"] = "production-verifier"
        with self.assertRaisesRegex(ValueError, "fixture-verifier"):
            self.build(verifier_attestation=attestation)

    def test_empty_fixture_evidence_id_is_rejected(self):
        for value in ("fixture-", "fixture-   "):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "non-empty"):
                    self.build(evidence_id=value)

    def test_non_fixture_producer_id_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "producer_id"):
            self.build(producer_id="production-producer")

    def test_empty_producer_version_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "producer_version"):
            self.build(producer_version=" ")

    def test_empty_metadata_bytes_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "non-empty"):
            self.build(metadata_bytes=b"")

    def test_missing_subject_identity_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "subject"):
            self.build(subject={"architecture": "amd64"})


if __name__ == "__main__":
    unittest.main()
