"""Fail-closed package candidate evidence gate for KPort.

This validates a caller-produced package/index/dependency assertion. It does not
download packages, verify signatures, resolve dependencies, or authorize installs.
"""
from __future__ import annotations
from typing import Any

REPOSITORY_BINDINGS = ("endpoint_identity", "source_origin", "suite", "component", "architecture", "metadata_digest", "snapshot_identity")
DEPENDENCY_FIELDS = ("name", "version", "architecture", "package_digest")


def _is_sha256_digest(value: str) -> bool:
    """Accept only the sha256: prefix followed by exactly 64 hex characters."""
    return (
        isinstance(value, str)
        and len(value) == 71
        and value.startswith("sha256:")
        and all(character in "0123456789abcdefABCDEF" for character in value[7:])
    )


def qualify_package_candidate(candidate: Any, *, expected_repository: dict[str, str]) -> dict[str, Any]:
    """Qualify exact package identity and complete same-architecture closure."""
    def reject(reason: str) -> dict[str, Any]:
        return {"qualified": False, "install_authorized": False, "reasons": [reason]}
    if not isinstance(candidate, dict):
        return reject("candidate must be an object")
    if not isinstance(expected_repository, dict) or set(expected_repository) != set(REPOSITORY_BINDINGS):
        return reject("complete expected repository binding is required")
    subject = candidate.get("repository")
    if not isinstance(subject, dict):
        return reject("repository evidence binding is required")
    for key in REPOSITORY_BINDINGS:
        if subject.get(key) != expected_repository[key]:
            return reject(f"repository binding mismatch: {key}")
    for key in ("name", "version", "architecture", "package_digest", "index_evidence_id"):
        value = candidate.get(key)
        if not isinstance(value, str) or not value.strip():
            return reject(f"{key} must be a non-empty string")
    if candidate["architecture"] != expected_repository["architecture"]:
        return reject("package architecture does not match repository evidence")
    if not _is_sha256_digest(candidate["package_digest"]):
        return reject("package digest must be a sha256 digest")
    if candidate.get("record_status") != "present":
        return reject("exact package record is not confirmed present")
    if candidate.get("index_evidence_qualified") is not True:
        return reject("package index evidence is not qualified")
    if candidate.get("dependency_closure_status") != "complete":
        return reject("dependency closure is not complete")
    closure = candidate.get("dependency_closure")
    if not isinstance(closure, list):
        return reject("dependency_closure must be a list")
    seen = set()
    for dep in closure:
        if not isinstance(dep, dict) or any(not isinstance(dep.get(k), str) or not dep[k].strip() for k in DEPENDENCY_FIELDS):
            return reject("every dependency requires exact name, version, architecture, and digest")
        if dep["architecture"] != candidate["architecture"]:
            return reject("dependency architecture differs from candidate architecture")
        if not _is_sha256_digest(dep["package_digest"]):
            return reject("dependency package digest must be a sha256 digest")
        identity = (dep["name"], dep["version"], dep["architecture"])
        if identity in seen:
            return reject("dependency closure contains duplicate package identities")
        seen.add(identity)
    return {"qualified": True, "install_authorized": False,
            "package": {key: candidate[key] for key in ("name", "version", "architecture", "package_digest")},
            "dependency_count": len(closure), "index_evidence_id": candidate["index_evidence_id"],
            "reasons": ["exact package candidate and declared dependency closure passed structural gates; package actions remain unauthorized"]}
