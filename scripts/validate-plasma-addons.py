#!/usr/bin/env python3
"""Fail-closed validation for KPort's optional third-party Plasma add-on registry."""
from __future__ import annotations

import argparse
import re
from pathlib import Path
from urllib.parse import urlparse

import yaml

SHA40 = re.compile(r"^[0-9a-f]{40}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
REQUIRED = {
    "id", "name", "kind", "source", "release", "compatibility", "policy", "qualification"
}


def validate(data: object) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["registry root must be a mapping"]
    if data.get("schema_version") != 1:
        errors.append("schema_version must be 1")
    addons = data.get("addons")
    if not isinstance(addons, list):
        return errors + ["addons must be a list"]
    seen: set[str] = set()
    for index, addon in enumerate(addons):
        prefix = f"addons[{index}]"
        if not isinstance(addon, dict):
            errors.append(f"{prefix} must be a mapping")
            continue
        missing = sorted(REQUIRED - addon.keys())
        errors.extend(f"{prefix} missing {key}" for key in missing)
        addon_id = addon.get("id")
        if not isinstance(addon_id, str) or not addon_id.strip():
            errors.append(f"{prefix}.id must be a non-empty string")
        elif addon_id in seen:
            errors.append(f"duplicate add-on id: {addon_id}")
        else:
            seen.add(addon_id)
        source = addon.get("source")
        release = addon.get("release")
        policy = addon.get("policy")
        qualification = addon.get("qualification")
        if not all(isinstance(x, dict) for x in (source, release, policy, qualification)):
            errors.append(f"{prefix} source, release, policy and qualification must be mappings")
            continue
        revision = source.get("revision")
        if not isinstance(revision, str) or not SHA40.fullmatch(revision):
            errors.append(f"{prefix}.source.revision must be a full 40-character lowercase Git commit")
        repository = source.get("repository")
        parsed = urlparse(repository if isinstance(repository, str) else "")
        if parsed.scheme != "https" or parsed.netloc != "github.com" or not parsed.path.strip("/"):
            errors.append(f"{prefix}.source.repository must be an HTTPS GitHub repository URL")
        if release.get("package_structure") != "Plasma/Applet":
            errors.append(f"{prefix}.release.package_structure must be Plasma/Applet")
        if release.get("license") != "GPL-2.0-or-later":
            errors.append(f"{prefix}.release.license must preserve GPL-2.0-or-later")
        if addon.get("kind") != "plasma-applet":
            errors.append(f"{prefix}.kind must be plasma-applet")
        if policy.get("default_enabled") is not False:
            errors.append(f"{prefix}.policy.default_enabled must remain false until qualified")
        if policy.get("user_scope_only") is not True:
            errors.append(f"{prefix}.policy.user_scope_only must be true")
        if policy.get("execute_upstream_installer_during_package_build") is not False:
            errors.append(f"{prefix} must not execute upstream installer during package build")
        if policy.get("execute_custom_tile_commands_as_root") is not False:
            errors.append(f"{prefix} custom tile commands must never run as root")
        status = qualification.get("status")
        artifact_url = qualification.get("artifact_url")
        digest = qualification.get("sha256")
        if status == "qualified":
            if not isinstance(artifact_url, str) or urlparse(artifact_url).scheme != "https":
                errors.append(f"{prefix}.qualification qualified status requires an HTTPS artifact_url")
            if not isinstance(digest, str) or not SHA256.fullmatch(digest):
                errors.append(f"{prefix}.qualification qualified status requires a verified SHA-256")
        elif status == "awaiting-verified-package-artifact":
            if artifact_url is not None or digest is not None:
                errors.append(f"{prefix} unqualified artifact URL and SHA-256 must remain null")
        else:
            errors.append(f"{prefix}.qualification.status is not a recognized fail-closed state")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registry", nargs="?", default="config/plasma-addons.yml")
    args = parser.parse_args()
    try:
        data = yaml.safe_load(Path(args.registry).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        print(f"registry load failed: {error}")
        return 1
    errors = validate(data)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print(f"Plasma add-on registry valid: {args.registry}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
