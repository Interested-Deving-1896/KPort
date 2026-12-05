#!/usr/bin/env python3
"""Validate KPort's read-only KDE Neon APT catalog against JSON Schema and policy."""
from pathlib import Path
import json
import sys

import yaml
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "config/apt-repositories.yml"
SCHEMA = ROOT / "docs/integrations/schemas/apt-repository-catalog-v1.schema.json"
REQUIRED = {
    "ubuntu-noble-main", "ubuntu-noble-security", "neon-user", "neon-testing",
    "neon-developer-stable", "neon-developer-unstable", "mozilla-firefox", "ubuntu-ddebs",
}
EDITIONS = {"user", "testing", "developer-stable", "developer-unstable"}


def load_yaml(path):
    with path.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def main():
    catalog = load_yaml(CATALOG)
    with SCHEMA.open(encoding="utf-8") as stream:
        schema = json.load(stream)
    Draft202012Validator.check_schema(schema)
    errors = sorted(
        Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(catalog),
        key=lambda error: (list(map(str, error.absolute_path)), error.message),
    )
    if errors:
        for error in errors:
            location = "/".join(map(str, error.absolute_path)) or "<root>"
            print(f"SCHEMA {location}: {error.message}", file=sys.stderr)
        raise ValueError(f"{len(errors)} JSON Schema validation error(s)")

    repositories = catalog["repositories"]
    ids = [item["id"] for item in repositories]
    if len(ids) != len(set(ids)):
        raise ValueError("repository IDs are not unique")
    if REQUIRED - set(ids):
        raise ValueError("missing IDs: " + ", ".join(sorted(REQUIRED - set(ids))))
    by_id = {item["id"]: item for item in repositories}

    for repository in repositories:
        rid = repository["id"]
        if repository["trust"] != "unknown":
            raise ValueError(f"{rid}: trust must remain unknown until cryptographic verification")
        if repository["optional"] and repository["enabled_by_default"]:
            raise ValueError(f"{rid}: optional source must be disabled by default")
        if repository["role"] == "neon-channel" and not repository.get("upstream_branch"):
            raise ValueError(f"{rid}: Neon channel requires an upstream branch")
        if repository["role"] == "optional-third-party" and repository.get("pin", {}).get("priority", 0) > 1000:
            raise ValueError(f"{rid}: pin priority exceeds policy ceiling")

    profiles = catalog["edition_profiles"]
    if set(profiles) != EDITIONS:
        raise ValueError("exactly four maintained edition mappings are required")
    for edition, profile in profiles.items():
        for rid in profile["repository_ids"]:
            repository = by_id[rid]
            if edition not in repository["editions"]:
                raise ValueError(f"{edition}: repository {rid} is not compatible with this edition")
    audit = catalog["mirror_audit"]
    if audit["user_fork_status"] == "synchronized" and audit["canonical_upstream_commit"] != audit["user_fork_commit"]:
        raise ValueError("user fork is marked synchronized but its pinned commit differs from canonical upstream")
    if audit["gitlab_mirror_behind_by"] > 0 and audit["gitlab_mirror_status"] != "stale":
        raise ValueError("GitLab mirror has upstream commits missing but is not marked stale")
    if audit["gitlab_mirror_behind_by"] == 0 and audit["gitlab_mirror_status"] == "stale":
        raise ValueError("GitLab mirror is marked stale despite zero commits behind")
    if audit["gitlab_mirror_behind_by"] > 0 and not audit["gitlab_mirror_changed_files"]:
        raise ValueError("GitLab mirror drift must include the observed changed-file list")
    print(f"JSON Schema and policy validation passed: {len(repositories)} APT sources, four editions; mirror audit consistent")


if __name__ == "__main__":
    try:
        main()
    except (OSError, json.JSONDecodeError, yaml.YAMLError, ValueError, KeyError, TypeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
