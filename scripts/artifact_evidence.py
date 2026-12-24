"""Structural validation for BDFS artifact inventory reports.

This module checks report shape and path metadata only. It does not verify
signatures, authenticate a host, or prove that an artifact was produced by BDFS.
"""
import re
from pathlib import PurePosixPath

SHA256 = re.compile(r"^[0-9a-f]{64}$")


class ArtifactEvidenceError(ValueError):
    """Raised when an artifact inventory violates the structural contract."""


def validate_artifact_inventory(report, *, max_artifacts=10000,
                                max_total_bytes=2 * 1024**3):
    if not isinstance(report, dict):
        raise ArtifactEvidenceError("artifact inventory must be an object")
    required = {"schema_version", "source_revision", "manifest_sha256", "artifacts"}
    if set(report) != required:
        raise ArtifactEvidenceError("artifact inventory has missing or unsupported fields")
    if report["schema_version"] != "1.0":
        raise ArtifactEvidenceError("unsupported artifact inventory schema_version")
    if not isinstance(report["source_revision"], str) or not re.fullmatch(r"[0-9a-f]{40}", report["source_revision"]):
        raise ArtifactEvidenceError("source_revision must be a full lowercase commit SHA")
    if not isinstance(report["manifest_sha256"], str) or not SHA256.fullmatch(report["manifest_sha256"]):
        raise ArtifactEvidenceError("manifest_sha256 must be a lowercase SHA-256 digest")
    artifacts = report["artifacts"]
    if not isinstance(artifacts, list) or len(artifacts) > max_artifacts:
        raise ArtifactEvidenceError("artifacts must be an array within the configured count limit")

    seen = set()
    total_bytes = 0
    normalized = []
    for index, artifact in enumerate(artifacts):
        if not isinstance(artifact, dict) or set(artifact) != {
            "path", "sha256", "size", "file_type", "symlink", "hardlink_count"
        }:
            raise ArtifactEvidenceError("artifacts[{}] has missing or unsupported fields".format(index))
        path = artifact["path"]
        if not isinstance(path, str) or not path or "\\" in path:
            raise ArtifactEvidenceError("artifacts[{}].path is invalid".format(index))
        parsed = PurePosixPath(path)
        if parsed.is_absolute() or any(part in ("", ".", "..") for part in path.split("/")):
            raise ArtifactEvidenceError("artifacts[{}].path must be a safe relative path".format(index))
        canonical = parsed.as_posix()
        if canonical != path or canonical in seen:
            raise ArtifactEvidenceError("artifact paths must be canonical and unique")
        seen.add(canonical)

        if not isinstance(artifact["sha256"], str) or not SHA256.fullmatch(artifact["sha256"]):
            raise ArtifactEvidenceError("artifacts[{}].sha256 is invalid".format(index))
        size = artifact["size"]
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            raise ArtifactEvidenceError("artifacts[{}].size must be a non-negative integer".format(index))
        if artifact["file_type"] != "regular":
            raise ArtifactEvidenceError("only regular files are admissible")
        hardlink_count = artifact["hardlink_count"]
        if artifact["symlink"] is not False or isinstance(hardlink_count, bool) or not isinstance(hardlink_count, int) or hardlink_count != 1:
            raise ArtifactEvidenceError("links are not admissible")
        total_bytes += size
        if total_bytes > max_total_bytes:
            raise ArtifactEvidenceError("artifact inventory exceeds total size limit")
        normalized.append({
            "path": canonical,
            "sha256": artifact["sha256"],
            "size": size,
            "file_type": "regular",
        })

    return {
        "source_revision": report["source_revision"],
        "manifest_sha256": report["manifest_sha256"],
        "artifacts": sorted(normalized, key=lambda item: item["path"]),
        "artifact_count": len(normalized),
        "total_bytes": total_bytes,
        "structurally_valid": True,
        "signature_verified": False,
        "host_identity_verified": False,
        "build_eligible": False,
    }
