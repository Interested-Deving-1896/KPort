"""Fixture-only evidence-envelope builder for deterministic offline tests.

This module is deliberately not a repository poller or production evidence
producer. It performs no network I/O and no signature verification. The
metadata digest is computed locally over caller-supplied fixture bytes. All
trust assertions and observations are explicitly test fixtures and must never
be used to qualify a real repository.
"""
from __future__ import annotations

import hashlib
from typing import Any


SUBJECT_FIELDS = (
    "endpoint_identity", "source_origin", "suite", "component",
    "architecture", "snapshot_identity",
)


def build_offline_fixture_envelope(
    *,
    metadata_bytes: bytes,
    subject: dict[str, str],
    observation: dict[str, Any],
    verifier_attestation: dict[str, str],
    evidence_id: str,
    source_record: str,
    producer_id: str = "kport-offline-fixture",
    producer_version: str = "1",
) -> dict[str, Any]:
    """Build a deterministic fixture envelope; never suitable for production."""
    if not isinstance(metadata_bytes, bytes) or not metadata_bytes:
        raise ValueError("metadata_bytes must be non-empty fixture bytes")
    if not isinstance(subject, dict) or any(
        not isinstance(subject.get(key), str) or not subject[key].strip()
        for key in SUBJECT_FIELDS
    ):
        raise ValueError("subject must provide every non-empty repository identity field")
    if not isinstance(observation, dict):
        raise ValueError("observation must be an object")
    if not isinstance(verifier_attestation, dict):
        raise ValueError("verifier_attestation must be an object")
    if (
        not isinstance(source_record, str)
        or not source_record.startswith("fixture://")
        or not source_record[len("fixture://"):].strip()
    ):
        raise ValueError("source_record must use fixture:// with a non-empty fixture reference")
    if (
        not isinstance(evidence_id, str)
        or not evidence_id.startswith("fixture-")
        or not evidence_id[len("fixture-"):].strip()
    ):
        raise ValueError("evidence_id must be explicitly fixture-prefixed and non-empty")
    if (
        not isinstance(producer_id, str)
        or not producer_id.startswith("kport-offline-fixture")
        or not producer_id.strip()
    ):
        raise ValueError("producer_id must identify the kport-offline-fixture producer")
    if not isinstance(producer_version, str) or not producer_version.strip():
        raise ValueError("producer_version must be a non-empty string")
    attestation_ref = verifier_attestation.get("attestation_ref")
    if (
        not isinstance(attestation_ref, str)
        or not attestation_ref.startswith("fixture://")
        or not attestation_ref[len("fixture://"):].strip()
    ):
        raise ValueError("attestation_ref must use fixture:// with a non-empty fixture reference")
    if verifier_attestation.get("verifier_id") != "fixture-verifier":
        raise ValueError("only the explicit fixture-verifier identity is accepted")
    if verifier_attestation.get("verification_result") != "valid":
        raise ValueError("fixture verifier result must be explicitly supplied as valid")
    digest = "sha256:" + hashlib.sha256(metadata_bytes).hexdigest()
    bound_subject = dict(subject)
    bound_subject["metadata_digest"] = digest
    return {
        "schema_version": "repository-evidence-envelope/v1",
        "evidence_id": evidence_id,
        "producer": {"id": producer_id, "version": producer_version},
        "verifier_attestation": dict(verifier_attestation),
        "subject": bound_subject,
        "observation": dict(observation),
        "provenance": {
            "source_record": source_record,
            "collection_method": "offline-fixture",
        },
    }
