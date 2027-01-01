"""Fail-closed structural gate for externally verified repository evidence.

This code does not verify signatures, hashes, network responses, trust anchors,
or trusted time. The caller must authenticate the verifier attestation out of
band, supply a trusted verifier allowlist, and supply an independently trusted
current-time value. An empty or malformed input fails closed.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterable

BINDINGS = ("endpoint_identity", "source_origin", "suite", "component",
            "architecture", "metadata_digest", "snapshot_identity")


def _is_sha256_digest(value: Any) -> bool:
    """Require sha256: followed by exactly 64 hexadecimal characters."""
    return (
        isinstance(value, str)
        and len(value) == 71
        and value.startswith("sha256:")
        and all(character in "0123456789abcdefABCDEF" for character in value[7:])
    )


def _time(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def validate_evidence_envelope(
    envelope: Any, *, expected_bindings: dict[str, str],
    trusted_verifiers: Iterable[str] = (), now: datetime | None = None,
    max_age_seconds: int = 3600,
) -> dict[str, Any]:
    """Validate envelope structure, exact bindings, and caller-supplied trust/time inputs."""
    def reject(reason: str) -> dict[str, Any]:
        return {"qualified": False, "install_authorized": False, "reasons": [reason]}

    if not isinstance(envelope, dict):
        return reject("envelope must be an object")
    required = {"schema_version", "evidence_id", "producer", "verifier_attestation",
                "subject", "observation", "provenance"}
    if required - envelope.keys() or envelope.get("schema_version") != "repository-evidence-envelope/v1":
        return reject("envelope is incomplete or has an unsupported schema version")
    if not isinstance(envelope.get("evidence_id"), str) or not envelope["evidence_id"].strip():
        return reject("evidence_id must be a non-empty string")

    producer = envelope.get("producer")
    provenance = envelope.get("provenance")
    att = envelope.get("verifier_attestation")
    subject = envelope.get("subject")
    obs = envelope.get("observation")
    if not all(isinstance(x, dict) for x in (producer, provenance, att, subject, obs)):
        return reject("producer, provenance, attestation, subject, and observation must be objects")
    if not all(isinstance(producer.get(k), str) and producer[k].strip()
               for k in ("id", "version")):
        return reject("producer identity and version are required")
    if not all(isinstance(provenance.get(k), str) and provenance[k].strip()
               for k in ("source_record", "collection_method")):
        return reject("source record and collection method are required")
    if not isinstance(expected_bindings, dict) or set(expected_bindings) != set(BINDINGS):
        return reject("caller must provide the complete expected subject binding")
    if not all(isinstance(expected_bindings[k], str) and expected_bindings[k].strip()
               for k in BINDINGS):
        return reject("expected subject bindings must be non-empty strings")
    for key in BINDINGS:
        if subject.get(key) != expected_bindings[key]:
            return reject(f"subject binding mismatch: {key}")
    if not _is_sha256_digest(subject.get("metadata_digest")):
        return reject("subject metadata digest must be a sha256 digest")

    if isinstance(trusted_verifiers, (str, bytes)):
        return reject("trusted verifier allowlist must be a collection of verifier IDs")
    try:
        allowed = set(trusted_verifiers)
    except TypeError:
        return reject("trusted verifier allowlist must be iterable")
    if not allowed or any(not isinstance(item, str) or not item.strip() for item in allowed):
        return reject("trusted verifier allowlist must contain non-empty verifier IDs")
    verifier = att.get("verifier_id")
    if not isinstance(verifier, str) or verifier not in allowed:
        return reject("verifier is not in the caller-supplied trusted verifier allowlist")
    if att.get("verification_result") != "valid":
        return reject("verifier attestation does not report valid verification")
    if not _is_sha256_digest(att.get("trust_anchor_digest")):
        return reject("trust anchor digest must be a sha256 digest")
    if not all(isinstance(att.get(k), str) and att[k].strip()
               for k in ("trust_policy_id", "attestation_ref")):
        return reject("trust policy identity and attestation reference are required")

    observed = _time(obs.get("observed_at"))
    verified = _time(att.get("verified_at"))
    expires = _time(att.get("expires_at"))
    if now is None:
        return reject("caller must supply an independently trusted current-time value")
    if not isinstance(now, datetime) or now.tzinfo is None:
        return reject("now must be a timezone-aware datetime supplied by a trusted caller")
    if isinstance(max_age_seconds, bool) or not isinstance(max_age_seconds, int) or max_age_seconds <= 0:
        return reject("max_age_seconds must be a positive integer")
    current = now.astimezone(timezone.utc)
    if observed is None or verified is None or expires is None:
        return reject("observation and attestation timestamps must be timezone-aware ISO-8601")
    age = (current - observed).total_seconds()
    if age < 0 or age > max_age_seconds:
        return reject("observation is future-dated or stale")
    if verified > current or expires <= current or verified < observed:
        return reject("attestation is not currently valid for this observation")
    if obs.get("transport_status") != "success":
        return reject("repository transport is unavailable")
    http_status = obs.get("http_status")
    if isinstance(http_status, bool) or not isinstance(http_status, int) or not 200 <= http_status < 300:
        return reject("repository HTTP response is not successful")
    if obs.get("metadata_status") != "valid" or obs.get("signature_status") != "valid":
        return reject("metadata or signature verification is not valid")
    if obs.get("snapshot_status") != "coherent":
        return reject("repository snapshot is not coherent")
    return {"qualified": True, "install_authorized": False,
            "verifier_id": verifier, "evidence_id": envelope["evidence_id"],
            "age_seconds": int(age),
            "reasons": ["evidence envelope passed structural and caller-supplied trust gates; package actions remain unauthorized"]}
