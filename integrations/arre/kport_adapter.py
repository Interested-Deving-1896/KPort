"""Read-only KPort mapping for UAAPI ARRE fixture records.

No hardware detector is executed here. Callers must supply explicit profile,
architecture, guest scope and timestamped records; this module never infers
guest identity or reads host hardware/files.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable, Mapping, Any


class RecallAdapterError(ValueError):
    """Raised when record evidence or requested scope is invalid."""


def _parse_time(value: Any) -> datetime:
    if not isinstance(value, str):
        raise RecallAdapterError("provenance.observed_at is required")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise RecallAdapterError("provenance.observed_at must be timezone-aware ISO-8601") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise RecallAdapterError("provenance.observed_at must be timezone-aware ISO-8601")
    return parsed.astimezone(timezone.utc)


def package_scope(repository: str, package: str, architecture: str, profile: str, guest: str) -> str:
    values = (repository, package, architecture, profile, guest)
    if not all(isinstance(value, str) and value.strip() for value in values):
        raise RecallAdapterError("repository, package, architecture, profile and guest are required")
    return (
        f"repo:{repository}/package:{package}/arch:{architecture}/"
        f"profile:{profile}/guest:{guest}"
    )


def recall_package_context(
    records: Iterable[Mapping[str, Any]],
    *,
    repository: str,
    package: str,
    architecture: str,
    profile: str,
    guest: str,
    now: str,
    max_age_seconds: int = 86400,
) -> list[dict[str, Any]]:
    """Return exact-scope package records with hardware freshness marked."""
    scope = package_scope(repository, package, architecture, profile, guest)
    instant = _parse_time(now)
    if not isinstance(max_age_seconds, int) or max_age_seconds < 0:
        raise RecallAdapterError("max_age_seconds must be a non-negative integer")

    selected: dict[str, dict[str, Any]] = {}
    for source in records:
        if not isinstance(source, Mapping):
            raise RecallAdapterError("record must be an object")
        record = dict(source)
        if record.get("scope") != scope:
            continue
        record_id = record.get("id")
        kind = record.get("kind")
        provenance = record.get("provenance")
        if not isinstance(record_id, str) or not record_id.strip():
            raise RecallAdapterError("record ID is required")
        if kind not in {"fact", "decision", "outcome", "inference", "unresolved", "proposal"}:
            raise RecallAdapterError("unsupported record kind")
        if not isinstance(record.get("content"), str) or not record["content"].strip():
            raise RecallAdapterError("record content is required")
        if not isinstance(provenance, Mapping) or not isinstance(provenance.get("source"), str) or not provenance["source"].strip():
            raise RecallAdapterError("provenance.source is required")
        tags = record.get("tags", [])
        if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
            raise RecallAdapterError("tags must be strings")
        observed = _parse_time(provenance.get("observed_at"))
        age = max(0.0, (instant - observed).total_seconds())
        result = {"record": record, "stale": ("hardware" in tags and age > max_age_seconds), "age_seconds": age}
        if record_id in selected and selected[record_id]["record"] != record:
            raise RecallAdapterError("conflicting duplicate record ID")
        selected[record_id] = result
    return [selected[key] for key in sorted(selected)]
