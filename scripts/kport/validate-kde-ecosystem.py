#!/usr/bin/env python3
"""Validate KPort's KDE ecosystem source registry without network access."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / "config" / "kde-ecosystem-sources.json"
EXPECTED = {
    "kde-invent": ("gitlab", "canonical_source_host"),
    "kde-github-mirror": ("github", "read_only_discovery_mirror"),
    "kde-bugzilla": ("bugzilla", "canonical_issue_tracker"),
}
FORBIDDEN_KEY_MARKERS = (
    "token", "password", "secret", "cookie", "private_key",
    "authorization", "api_key", "credential",
)


def validate(data: object) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["registry must be a JSON object"]
    if data.get("contract") != "kport.kde-ecosystem-sources/v1":
        errors.append("unsupported or missing contract")
    policy = data.get("policy")
    required_policy = {
        "default_access": "read_only",
        "upstream_writes_enabled": False,
        "automatic_mirroring": False,
        "automatic_issue_mutations": False,
        "automatic_package_admission": False,
        "require_immutable_revision_for_builds": True,
    }
    if not isinstance(policy, dict) or any(policy.get(k) != v for k, v in required_policy.items()):
        errors.append("policy must remain read-only, non-mutating, and pin builds to immutable revisions")
    sources = data.get("sources")
    if not isinstance(sources, list):
        return errors + ["sources must be an array"]
    ids: set[str] = set()
    by_id: dict[str, dict] = {}
    for index, source in enumerate(sources):
        where = f"sources[{index}]"
        if not isinstance(source, dict):
            errors.append(f"{where} must be an object")
            continue
        sid = source.get("id")
        if not isinstance(sid, str) or not sid:
            errors.append(f"{where}.id must be a non-empty string")
            continue
        if sid in ids:
            errors.append(f"duplicate source id: {sid}")
        ids.add(sid)
        by_id[sid] = source
        expected = EXPECTED.get(sid)
        if expected and (source.get("kind"), source.get("role")) != expected:
            errors.append(f"{sid} has an invalid kind/role pairing")
        if source.get("access") != "read_only" or source.get("write_enabled") is not False:
            errors.append(f"{sid} must be read-only with writes disabled")
        for field in ("base_url", "api_url"):
            value = source.get(field)
            parsed = urlparse(value) if isinstance(value, str) else None
            if not parsed or parsed.scheme != "https" or not parsed.netloc:
                errors.append(f"{sid}.{field} must be an absolute HTTPS URL")
        lowered = [str(k).lower() for k in source]
        if any(marker in key for key in lowered for marker in FORBIDDEN_KEY_MARKERS):
            errors.append(f"{sid} contains a credential-bearing field")
        if sid == "kde-github-mirror" and source.get("role") != "read_only_discovery_mirror":
            errors.append("GitHub organization must remain a read-only discovery mirror")
        if sid == "kde-bugzilla":
            endpoints = source.get("endpoints")
            if not isinstance(endpoints, dict) or not all(k in endpoints for k in ("bugs", "products", "components")):
                errors.append("KDE Bugzilla must declare bug, product, and component read endpoints")
    for sid in EXPECTED:
        if sid not in ids:
            errors.append(f"missing required KDE source: {sid}")
    if "kde-invent" in by_id and "source_revision" not in by_id["kde-invent"].get("authority", []):
        errors.append("KDE Invent must own canonical source revision authority")
    if "kde-bugzilla" in by_id and "bug_identity" not in by_id["kde-bugzilla"].get("authority", []):
        errors.append("KDE Bugzilla must own canonical bug identity")
    return errors


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    errors = validate(data)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"OK: {path} satisfies kport.kde-ecosystem-sources/v1")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
