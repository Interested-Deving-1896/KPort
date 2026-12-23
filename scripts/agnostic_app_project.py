"""Translate a validated shared project manifest into a KPort package plan.

No package recipe is written and no repository is published by this command.
"""
import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

SHA = re.compile(r"^[0-9a-f]{40}$")
PROJECT_TYPES = {"application", "library", "framework", "tool", "ide", "aggregate"}
BUILD_SYSTEMS = {"gnustep-make", "cmake", "meson", "autotools", "make", "cargo", "go", "npm", "python", "custom-adapter"}
DEPENDENCY_KINDS = {"build", "runtime", "test", "optional"}


def _nonempty_string(value):
    return isinstance(value, str) and bool(value.strip())


def validate_manifest(manifest):
    if not isinstance(manifest, dict):
        raise ValueError("manifest must be a JSON object")
    required = ("schema_version", "project_id", "name", "version", "project_type", "source", "license", "build")
    missing = [key for key in required if key not in manifest]
    if missing:
        raise ValueError("missing fields: " + ", ".join(missing))
    if manifest["schema_version"] != "1.0":
        raise ValueError("unsupported schema_version")
    if not isinstance(manifest["project_id"], str) or not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", manifest["project_id"]):
        raise ValueError("invalid project_id")
    if not all(_nonempty_string(manifest[key]) for key in ("name", "version")):
        raise ValueError("name and version must be non-empty strings")
    if not isinstance(manifest["project_type"], str) or manifest["project_type"] not in PROJECT_TYPES:
        raise ValueError("unsupported project_type")

    source = manifest["source"]
    if not isinstance(source, dict):
        raise ValueError("source must be an object")
    repository = source.get("repository")
    try:
        parsed = urlparse(repository) if isinstance(repository, str) else None
        valid_url = bool(parsed and parsed.scheme == "https" and parsed.hostname
                         and not parsed.username and not parsed.password)
    except ValueError:
        valid_url = False
    if not valid_url:
        raise ValueError("source.repository must be HTTPS with a hostname and no embedded credentials")
    if not isinstance(source.get("revision"), str) or not SHA.fullmatch(source["revision"]):
        raise ValueError("source revision must be a full lowercase commit SHA")

    license_data = manifest["license"]
    if not isinstance(license_data, dict) or not _nonempty_string(license_data.get("expression")):
        raise ValueError("license.expression must be a non-empty string")

    build = manifest["build"]
    if not isinstance(build, dict) or not isinstance(build.get("system"), str) or build.get("system") not in BUILD_SYSTEMS:
        raise ValueError("unsupported build.system")
    if "adapter" in build and not _nonempty_string(build["adapter"]):
        raise ValueError("build.adapter must be a non-empty string")
    targets = build.get("targets", [])
    if not isinstance(targets, list) or any(not isinstance(item, str) for item in targets):
        raise ValueError("build.targets must be an array of strings")

    dependencies = manifest.get("dependencies", [])
    if not isinstance(dependencies, list):
        raise ValueError("dependencies must be an array")
    for index, dependency in enumerate(dependencies):
        if not isinstance(dependency, dict):
            raise ValueError("dependencies[{}] must be an object".format(index))
        if not _nonempty_string(dependency.get("name")) or not isinstance(dependency.get("kind"), str) or dependency.get("kind") not in DEPENDENCY_KINDS:
            raise ValueError("dependencies[{}] requires a non-empty name and supported kind".format(index))
        if "constraint" in dependency and not isinstance(dependency["constraint"], str):
            raise ValueError("dependencies[{}].constraint must be a string".format(index))
    return manifest


def package_plan(manifest):
    validate_manifest(manifest)
    dependencies = manifest.get("dependencies", [])
    return {
        "mode": "plan-only",
        "package_id": manifest["project_id"],
        "version": manifest["version"],
        "source": manifest["source"],
        "license": manifest["license"]["expression"],
        "build_backend": manifest["build"].get("adapter") or manifest["build"]["system"],
        "dependency_mapping": sorted(dependencies, key=lambda d: (d["kind"], d["name"])),
        "steps": ["resolve-kport-dependency-versions", "consume-attested-bdfs-artifacts",
                  "generate-reviewable-pacscript", "build-package-in-disposable-root",
                  "test-install-and-removal", "validate-repository-metadata"],
        "publish": False,
        "writes_performed": False
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    args = parser.parse_args(argv)
    try:
        data = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        print(json.dumps(package_plan(data), indent=2, sort_keys=True))
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print("kport-app-project: " + str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
