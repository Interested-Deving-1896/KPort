"""Pure offline classifier for caller-supplied repository observations.

This module performs no network, APT, package, signature, or filesystem operations.
Signature/digest statuses are evidence assertions from an external verifier; this
module does not perform cryptographic verification or authorize package actions.
"""
from __future__ import annotations

from typing import Any

HEALTH_STATES = {"healthy", "degraded", "unavailable", "stale", "inconsistent", "untrusted"}
REQUIRED = {
    "endpoint_identity", "source_origin", "suite", "component", "architecture",
    "metadata_digest", "observed_at", "observed_age_seconds", "transport_status",
    "http_status", "metadata_status", "snapshot_status", "signature_status",
    "package_status",
}


def classify_observation(observation: Any, *, max_age_seconds: int = 3600) -> dict[str, Any]:
    """Classify one bound observation; never authorizes install/upgrade operations."""
    if not isinstance(observation, dict):
        return {"health_state": "inconsistent", "package_presence": "unknown",
                "evidence_qualified": False, "install_authorized": False,
                "reasons": ["observation must be an object"]}
    missing = sorted(REQUIRED - observation.keys())
    if missing:
        return {"health_state": "inconsistent", "package_presence": "unknown",
                "evidence_qualified": False, "install_authorized": False,
                "reasons": ["missing bindings: " + ", ".join(missing)]}
    for key in ("endpoint_identity", "source_origin", "suite", "component",
                "architecture", "metadata_digest", "observed_at"):
        if not isinstance(observation.get(key), str) or not observation[key].strip():
            return {"health_state": "inconsistent", "package_presence": "unknown",
                    "evidence_qualified": False, "install_authorized": False,
                    "reasons": [f"{key} must be a non-empty string"]}
    age = observation["observed_age_seconds"]
    if not isinstance(age, int) or isinstance(age, bool) or age < 0:
        return {"health_state": "inconsistent", "package_presence": "unknown",
                "evidence_qualified": False, "install_authorized": False,
                "reasons": ["observed_age_seconds must be a non-negative integer"]}
    transport = observation["transport_status"]
    http = observation["http_status"]
    if transport in {"timeout", "connection_error", "dns_error"}:
        return {"health_state": "unavailable", "package_presence": "unknown",
                "evidence_qualified": False, "install_authorized": False,
                "reasons": [f"transport failure: {transport}"]}
    if transport != "success" or not isinstance(http, int) or not 200 <= http < 300:
        return {"health_state": "unavailable", "package_presence": "unknown",
                "evidence_qualified": False, "install_authorized": False,
                "reasons": ["transport/HTTP response is not successful"]}
    if observation["signature_status"] == "invalid" or observation["metadata_status"] == "digest_mismatch":
        return {"health_state": "untrusted", "package_presence": "unknown",
                "evidence_qualified": False, "install_authorized": False,
                "reasons": ["signature or metadata digest is invalid"]}
    if observation["signature_status"] != "valid" or observation["metadata_status"] != "valid":
        return {"health_state": "degraded", "package_presence": "unknown",
                "evidence_qualified": False, "install_authorized": False,
                "reasons": ["signature and metadata integrity are not verified"]}
    if observation["snapshot_status"] != "coherent":
        return {"health_state": "inconsistent", "package_presence": "unknown",
                "evidence_qualified": False, "install_authorized": False,
                "reasons": ["metadata snapshot is incomplete or inconsistent"]}
    if age > max_age_seconds:
        return {"health_state": "stale", "package_presence": "unknown",
                "evidence_qualified": False, "install_authorized": False,
                "reasons": ["observation exceeds freshness limit"]}
    package = observation["package_status"]
    if package not in {"present", "absent", "unknown"}:
        return {"health_state": "inconsistent", "package_presence": "unknown",
                "evidence_qualified": False, "install_authorized": False,
                "reasons": ["package_status must be present, absent, or unknown"]}
    return {"health_state": "healthy", "package_presence": package,
            "evidence_qualified": True, "install_authorized": False,
            "reasons": ["observation is internally qualified; package actions remain unauthorized"]}
