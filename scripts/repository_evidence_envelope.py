""""Fail-closed structural gate for externally verified repository evidence.

This code does not verify signatures, hashes, network responses, or trust anchors.
The caller must authenticate the verifier attestation out-of-band and supply an
explicit verifier allowlist. An empty allowlist qualifies nothing.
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
    """Validate required binding, verifier identity, attestation window and status."""
    def reject(reason: str) -> dict[str, Any]:
        return {"qualified": False, "install_authorized": False, "reasons": [reason]}
    if not isinstance(envelope, dict):
        return reject("envelope must be an object")
    required = {"schema_version", "evidence_id", "producer", "verifier_attestation",
                "subject", "observation", "provenance"}
    if required - envelope.keys() or envelope.get("schema_version") != "repository-evidence-envelope/v1":
        return reject("envelope is incomplete or has an unsupported schema version")
    att = envelope.get("verifier_attestation")
    subject = envelope.get("subject")
    obs = envelope.get("observation")
    if not all(isinstance(x, dict) for x in (att, subject, obs)):
        return reject("attestation, subject, and observation must be objects")
    if not isinstance(expected_bindings, dict) or set(expected_bindings) != set(BINDINGS):
        return reject("caller must provide the complete expected subject binding")
    for key in BINDINGS:
        if subject.get(key) != expected_bindings[key]:
            return reject(f"subject binding mismatch: {key}")
    if not _is_sha256_digest(subject.get("metadata_digest")):
        return reject("subject metadata digest must be a sha256 digest")
    verifier = att.get("verifier_id")
    if not isinstance(verifier, str) or verifier not in set(trusted_verifiers):
        return reject("verifier is not in the caller-supplied trusted verifier allowlist")
    if att.get("verification_result") != "valid":
        return reject("verifier attestation does not report valid verification")
    if not _is_sha256_digest(att.get("trust_anchor_digest")):
        return reject("trust anchor digest must be a sha256 digest")
    if not all(isinstance(att.get(k), str) and att[k].strip()
               for k in ("trust_policy_id", "attestation_ref")):
        return reject("trust policy identity and attestation reference are required")
    observed, verified, expires = (_time(obs.get("observed_at")),
                                   _time(att.get("verified_at")),
                                   _time(att.get("expires_at")))
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        return reject("now must be timezone-aware")
    current = current.astimezone(timezone.utc)
    if observed is None or verified is None or expires is None:
        return reject("observation and attestation timestamps must be timezone-aware ISO-8601")
    age = (current - observed).total_seconds()
    if age < 0 or age > max_age_seconds:
        return reject("observation is future-dated or stale")
    if verified > current or expires <= current or verified < observed:
        return reject("attestation is not currently valid for this observation")
    if obs.get("transport_status") != "success" or not isinstance(obs.get("http_status"), int) or not 200 <= obs["http_status"] < 300:
        return reject("repository transport is unavailable")
    if obs.get("metadata_status") != "valid" or obs.get("signature_status") != "valid":
        return reject("metadata or signature verification is not valid")
    if obs.get("snapshot_status") != "coherent":
        return reject("repository snapshot is not coherent")
    return {"qualified": True, "install_authorized": False,
            "verifier_id": verifier, "evidence_id": envelope["evidence_id"],
            "age_seconds": int(age),
            "reasons": ["evidence envelope passed structural and caller-supplied trust gates; package actions remain unauthorized"]}
