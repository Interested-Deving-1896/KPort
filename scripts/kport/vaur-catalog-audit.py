#!/usr/bin/env python3
"""Validate a local VAUR snapshot against KPort's KDE-first Qt/QML scope.

This tool is intentionally offline: it never contacts VAUR, downloads recipes,
executes PKGBUILDs, installs packages, or changes KPort package sources.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ALLOWED_REPOSITORIES = {"bflycomputer/vaur", "Interested-Deving-1896/vaur"}
PIN_POLICIES = {"pinned", "vcs_exception", "maintainer_approved_exception", "unknown"}
ALLOWED_SCOPES = {
    "qt_framework", "qml_module", "kde_framework", "kde_application",
    "plasma_component", "kde_integration",
}
ALLOWED_TECHNOLOGIES = {
    "Qt", "QML", "Kirigami", "KDE Frameworks", "Plasma", "KWin",
    "KDE Gear", "KDE Connect", "KDE Neon",
}
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


def validate(snapshot: dict, max_age_days: int = 7) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    if snapshot.get("schema") != "kport.vaur-package-evidence.v1":
        errors.append("unsupported or missing snapshot schema")
    source = snapshot.get("source")
    if not isinstance(source, dict):
        errors.append("source provenance must be an object")
        source = {}
    repository = source.get("repository")
    if repository not in ALLOWED_REPOSITORIES:
        errors.append("source repository is not an approved VAUR upstream/fork")
    commit = source.get("commit")
    if not isinstance(commit, str) or not SHA_RE.fullmatch(commit):
        errors.append("source commit must be a full 40-character immutable Git SHA")
    retrieved = source.get("retrieved_at")
    parsed = None
    if isinstance(retrieved, str):
        try:
            parsed = datetime.fromisoformat(retrieved.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                raise ValueError("timezone missing")
        except ValueError:
            errors.append("retrieved_at must be timezone-aware ISO-8601")
    else:
        errors.append("retrieved_at is required")
    stale = False
    if parsed is not None:
        age = (datetime.now(timezone.utc) - parsed.astimezone(timezone.utc)).total_seconds()
        if age < -300:
            errors.append("snapshot retrieval time is in the future")
        elif age > max_age_days * 86400:
            stale = True
            warnings.append("snapshot is stale; all package decisions require refresh/review")

    packages = snapshot.get("packages")
    if not isinstance(packages, list):
        errors.append("packages must be an array")
        packages = []
    seen: set[str] = set()
    counts = {"safe": 0, "held": 0, "review_required": 0, "excluded_out_of_scope": 0}
    results = []
    for index, package in enumerate(packages):
        if not isinstance(package, dict):
            errors.append(f"packages[{index}] must be an object")
            continue
        name = package.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"packages[{index}] has no package name")
            continue
        if name in seen:
            errors.append(f"duplicate package name: {name}")
            continue
        seen.add(name)
        status = package.get("status")
        if status not in {"safe", "held"}:
            errors.append(f"{name}: status must be safe or held")
            continue
        if not isinstance(package.get("metadata_reproducible"), bool):
            errors.append(f"{name}: metadata_reproducible must be boolean")
            continue
        pin_policy = package.get("source_pin_policy")
        if pin_policy not in PIN_POLICIES:
            errors.append(f"{name}: invalid source_pin_policy")
            continue
        architectures = package.get("architectures")
        if not isinstance(architectures, list) or not architectures or not all(
            isinstance(item, str) and item.strip() for item in architectures
        ):
            errors.append(f"{name}: architectures must be a non-empty string array")
            continue
        reviewers = package.get("reviewed_by", [])
        if not isinstance(reviewers, list) or not all(isinstance(item, str) for item in reviewers):
            errors.append(f"{name}: reviewed_by must be a string array")
            continue
        score = package.get("review_score")
        if score is not None and (
            isinstance(score, bool) or not isinstance(score, (int, float)) or not 1 <= score <= 10
        ):
            errors.append(f"{name}: review_score, when present, must be between 1 and 10")
            continue

        scope = package.get("kport_scope")
        technologies = package.get("technologies")
        scope_valid = (
            isinstance(scope, str) and scope in ALLOWED_SCOPES
            and isinstance(technologies, list) and bool(technologies)
            and all(isinstance(item, str) and item in ALLOWED_TECHNOLOGIES for item in technologies)
        )
        if status == "held":
            # VAUR's hold is an unconditional block, including when KPort scope
            # metadata is missing or out of scope. Preserve the hold visibly.
            disposition = "held"
            reason = "VAUR held status blocks promotion regardless of KPort scope"
            if not scope_valid:
                warnings.append(f"{name}: held by VAUR; KDE/Qt scope is also missing or not allowlisted")
            counts[disposition] += 1
            results.append({
                "name": name, "vaur_status": status, "disposition": disposition,
                "kport_scope": scope, "technologies": technologies,
                "reason": reason,
            })
            continue

        if not scope_valid:
            disposition = "review_required" if scope is None or technologies is None else "excluded_out_of_scope"
            if disposition == "review_required":
                warnings.append(f"{name}: missing KDE/Qt scope evidence; excluded pending review")
            else:
                warnings.append(f"{name}: package is outside KPort's KDE-first Qt/QML scope")
            counts[disposition] += 1
            results.append({
                "name": name, "vaur_status": status, "disposition": disposition,
                "kport_scope": scope, "technologies": technologies,
                "reason": "KDE/Qt scope evidence missing or not allowlisted",
            })
            continue

        disposition = status
        if status == "safe" and (not package["metadata_reproducible"] or pin_policy == "unknown"):
            disposition = "review_required"
        if status == "safe" and pin_policy == "maintainer_approved_exception":
            warnings.append(f"{name}: source pin exception requires consumer-side review")
            disposition = "review_required"
        if status == "held":
            disposition = "held"
        if stale and disposition == "safe":
            disposition = "review_required"
        counts[disposition] += 1
        results.append({
            "name": name,
            "vaur_status": status,
            "disposition": disposition,
            "kport_scope": scope,
            "technologies": sorted(set(technologies)),
            "architectures": sorted(set(architectures)),
            "metadata_reproducible": package["metadata_reproducible"],
            "source_pin_policy": pin_policy,
            "reviewed_by": reviewers,
            "review_score": score,
            "review_score_semantics": "evidence_only_not_a_policy_threshold",
        })

    return {
        "schema": "kport.vaur-audit-report.v2",
        "source": {"repository": repository, "commit": commit, "retrieved_at": retrieved},
        "scope": "kde_first_qt_qml_only",
        "counts": counts,
        "packages": sorted(results, key=lambda item: item["name"]),
        "warnings": warnings,
        "errors": errors,
        "valid": not errors,
        "mode": "offline_snapshot_validation_only",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--max-age-days", type=int, default=7)
    args = parser.parse_args()
    try:
        snapshot = json.loads(args.snapshot.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"valid": False, "errors": [str(exc)]}, indent=2))
        return 2
    if not isinstance(snapshot, dict):
        print(json.dumps({"valid": False, "errors": ["snapshot root must be an object"]}, indent=2))
        return 2
    report = validate(snapshot, args.max_age_days)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
