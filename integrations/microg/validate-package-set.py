#!/usr/bin/env python3
"""Validate a KPort MicroG APK package-set manifest without network access."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path, PurePosixPath

MANIFEST_KEYS = {
    "schema_version",
    "package_set_id",
    "target_id",
    "bdfs_namespace",
    "android_api_level",
    "abi",
    "adapter_state",
    "packages",
}
PACKAGE_KEYS = {
    "package_id",
    "package_name",
    "version",
    "apk_path",
    "sha256",
    "signing_certificate_sha256",
    "source_commit",
    "bdfs_artifact_ref",
    "qualification",
}
IDENTIFIER = re.compile(r"[a-z0-9][a-z0-9._-]{2,63}")
PACKAGE_ID = re.compile(r"[a-z0-9][a-z0-9._-]{1,63}")
PACKAGE_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.]*")
SHA256 = re.compile(r"[a-f0-9]{64}")
GIT_COMMIT = re.compile(r"[a-f0-9]{40}")
SUPPORTED_ABIS = {"arm64-v8a", "armeabi-v7a", "x86_64", "x86"}
ADAPTER_STATES = {"contract-only", "ready-for-verified-artifacts"}


def _safe_apk_path(value: object) -> bool:
    """Accept only normalized, relative POSIX paths ending in .apk."""
    if not isinstance(value, str) or not value or "\\" in value:
        return False
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        return False
    path = PurePosixPath(value)
    return (
        not path.is_absolute()
        and value == path.as_posix()
        and all(part not in {"", ".", ".."} for part in value.split("/"))
        and path.suffix == ".apk"
    )


def validate(data: object) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["manifest root must be an object"]

    if set(data) != MANIFEST_KEYS:
        errors.append("manifest keys must match the version 1.0 package-set contract")
    if data.get("schema_version") != "1.0":
        errors.append("unsupported schema_version")

    for key in ("package_set_id", "target_id"):
        value = data.get(key)
        if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
            errors.append(f"invalid {key}")

    target = data.get("target_id")
    namespace = data.get("bdfs_namespace")
    if not isinstance(namespace, str) or (
        isinstance(target, str)
        and namespace != f"var/lib/bdfs/namespaces/microg/{target}"
    ):
        errors.append(
            "bdfs_namespace must resolve to the target's canonical MicroG namespace"
        )

    api_level = data.get("android_api_level")
    if isinstance(api_level, bool) or not isinstance(api_level, int) or api_level < 1:
        errors.append("android_api_level must be a positive integer")
    abi = data.get("abi")
    if not isinstance(abi, str) or abi not in SUPPORTED_ABIS:
        errors.append("unsupported abi")

    adapter_state = data.get("adapter_state")
    if not isinstance(adapter_state, str) or adapter_state not in ADAPTER_STATES:
        errors.append("unsupported adapter_state")

    packages = data.get("packages")
    if not isinstance(packages, list):
        return errors + ["packages must be an array"]

    seen_ids: set[str] = set()
    seen_names: set[str] = set()
    seen_paths: set[str] = set()

    for index, item in enumerate(packages):
        prefix = f"packages[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{prefix} must be an object")
            continue
        if set(item) != PACKAGE_KEYS:
            errors.append(f"{prefix} has missing or unexpected keys")
            continue

        for key, pattern in (
            ("package_id", PACKAGE_ID),
            ("package_name", PACKAGE_NAME),
            ("sha256", SHA256),
            ("signing_certificate_sha256", SHA256),
            ("source_commit", GIT_COMMIT),
        ):
            value = item.get(key)
            if not isinstance(value, str) or not pattern.fullmatch(value):
                errors.append(f"{prefix}.{key} is invalid")

        version = item.get("version")
        if not isinstance(version, str) or not version.strip():
            errors.append(f"{prefix}.version is required")

        apk_path = item.get("apk_path")
        if not _safe_apk_path(apk_path):
            errors.append(f"{prefix}.apk_path must be a safe relative APK path")

        artifact_ref = item.get("bdfs_artifact_ref")
        if not isinstance(artifact_ref, str) or not artifact_ref.strip():
            errors.append(f"{prefix}.bdfs_artifact_ref is required")

        if item.get("qualification") != "verified":
            errors.append(f"{prefix} is not verified and cannot be delivered")

        package_id = item.get("package_id")
        if isinstance(package_id, str):
            if package_id in seen_ids:
                errors.append(f"{prefix}.package_id is duplicated")
            seen_ids.add(package_id)

        package_name = item.get("package_name")
        if isinstance(package_name, str):
            if package_name in seen_names:
                errors.append(f"{prefix}.package_name is duplicated")
            seen_names.add(package_name)

        if isinstance(apk_path, str) and _safe_apk_path(apk_path):
            if apk_path in seen_paths:
                errors.append(f"{prefix}.apk_path is duplicated")
            seen_paths.add(apk_path)

    if adapter_state == "ready-for-verified-artifacts" and not packages:
        errors.append("ready adapter requires at least one verified package")
    if adapter_state == "contract-only" and packages:
        errors.append("contract-only adapter must not contain deliverable packages")

    return errors


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: validate-package-set.py PACKAGE_SET.json", file=sys.stderr)
        return 2
    try:
        data = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"cannot read package set: {exc}", file=sys.stderr)
        return 1

    errors = validate(data)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print(
        f"MicroG package set valid: {data['package_set_id']} "
        f"({len(data['packages'])} package(s))"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
