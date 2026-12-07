"""Read-only source discovery and deterministic planning for experimental KDE lanes.

This module deliberately does not build, install, publish, or deploy packages.
It discovers real Git refs, pins immutable object IDs, and requires an explicit
compatibility attestation before producing a plan.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

STATES = ("unknown", "absent", "development-snapshot", "alpha", "beta", "release-candidate", "stable")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


class DiscoveryError(RuntimeError):
    pass


def classify_ref(ref: str) -> str:
    value = ref.lower()
    if re.search(r"(?:^|[./_-])alpha(?:[./_-]|\d|$)", value):
        return "alpha"
    if re.search(r"(?:^|[./_-])beta(?:[./_-]|\d|$)", value):
        return "beta"
    if re.search(r"(?:^|[./_-])(?:rc|release-candidate)(?:[./_-]|\d|$)", value):
        return "release-candidate"
    if ref.startswith("refs/tags/"):
        return "stable"
    if ref.startswith("refs/heads/"):
        return "development-snapshot"
    return "unknown"


def parse_ls_remote(output: str) -> list[dict[str, str]]:
    refs: list[dict[str, str]] = []
    for line in output.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t", 1)
        if len(parts) != 2:
            raise DiscoveryError(f"malformed ls-remote record: {line!r}")
        sha, ref = parts
        if not SHA_RE.fullmatch(sha):
            raise DiscoveryError(f"invalid immutable object id for {ref!r}")
        refs.append({"ref": ref, "sha": sha, "state": classify_ref(ref)})
    return sorted(refs, key=lambda item: (item["ref"], item["sha"]))


def discover_origin(origin: str, runner=subprocess.run) -> dict[str, Any]:
    if not origin.startswith("https://"):
        raise DiscoveryError("only HTTPS Git origins are permitted")
    try:
        result = runner(
            ["git", "ls-remote", "--heads", "--tags", "--refs", origin],
            check=True, capture_output=True, text=True, timeout=90,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return {"availability": "unknown", "refs": [], "error": str(exc)}
    refs = parse_ls_remote(result.stdout)
    if not refs:
        state = "absent"
    else:
        rank = {name: index for index, name in enumerate(STATES)}
        state = max((item["state"] for item in refs), key=rank.__getitem__)
    return {"availability": state, "refs": refs}


def discover(config: dict[str, Any], runner=subprocess.run) -> dict[str, Any]:
    projects = config.get("projects")
    if not isinstance(projects, dict) or not projects:
        raise DiscoveryError("config.projects must be a non-empty object")
    result = {
        "schema_version": 1,
        "lane": config.get("lane"),
        "projects": {},
        "execution": config.get("execution", {}),
    }
    for name, project in sorted(projects.items()):
        origin = project.get("origin", "") if isinstance(project, dict) else ""
        result["projects"][name] = {"origin": origin, **discover_origin(origin, runner)}
    return result


def make_plan(discovery: dict[str, Any], selections: dict[str, Any]) -> dict[str, Any]:
    projects = discovery.get("projects", {})
    selected = selections.get("projects", {})
    if set(selected) != set(projects):
        raise DiscoveryError("selections must explicitly cover every discovered project")
    pins = {}
    for name in sorted(projects):
        requested = selected[name]
        if not isinstance(requested, dict):
            raise DiscoveryError(f"{name}: selection must be an object")
        ref = requested.get("ref")
        compatibility = requested.get("compatibility")
        if not isinstance(ref, str) or not ref:
            raise DiscoveryError(f"{name}: an exact upstream ref is required")
        project = projects[name]
        origin = project.get("origin")
        parsed_origin = urlsplit(origin if isinstance(origin, str) else "")
        if parsed_origin.scheme != "https" or not parsed_origin.hostname or parsed_origin.username or parsed_origin.password or parsed_origin.query or parsed_origin.fragment:
            raise DiscoveryError(f"{name}: discovery origin must be a credential-free HTTPS URL")
        if project.get("availability") in ("unknown", "absent"):
            raise DiscoveryError(f"{name}: upstream availability is not sufficient to create a plan")
        refs = project.get("refs")
        if not isinstance(refs, list):
            raise DiscoveryError(f"{name}: discovered refs must be a list")
        match = next((item for item in refs if isinstance(item, dict) and item.get("ref") == ref), None)
        if match is None:
            raise DiscoveryError(f"{name}: selected ref was not discovered upstream")
        sha = match.get("sha")
        if not isinstance(sha, str) or not SHA_RE.fullmatch(sha):
            raise DiscoveryError(f"{name}: selected ref has no valid immutable object ID")
        if not isinstance(compatibility, dict) or compatibility.get("verified") is not True:
            raise DiscoveryError(f"{name}: explicit compatibility evidence is required")
        evidence = compatibility.get("evidence")
        if not isinstance(evidence, list) or not evidence or any(not isinstance(item, str) or not item.strip() for item in evidence):
            raise DiscoveryError(f"{name}: compatibility evidence must be a non-empty list of references")
        pins[name] = {
            "origin": origin,
            "ref": match["ref"],
            "sha": sha,
            "availability": match.get("state", "unknown"),
            "compatibility": compatibility,
        }
    body = {
        "schema_version": 1,
        "lane": discovery.get("lane"),
        "mode": "plan-only",
        "projects": pins,
        "build_enabled": False,
        "staging_enabled": False,
        "publication_enabled": False,
        "deployment_enabled": False,
        "upstream_writes_enabled": False,
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    body["plan_sha256"] = hashlib.sha256(canonical).hexdigest()
    return body


def config_from_catalog(catalog: dict[str, Any]) -> dict[str, Any]:
    """Create a complete, metadata-preserving read-only discovery config."""
    catalogs = catalog.get("catalogs")
    if not isinstance(catalogs, dict):
        raise DiscoveryError("catalog.catalogs must be an object")
    projects: dict[str, dict[str, Any]] = {}
    for family in ("qt", "kde"):
        section = catalogs.get(family)
        if not isinstance(section, dict) or not isinstance(section.get("repositories"), list):
            raise DiscoveryError(f"catalog.catalogs.{family}.repositories must be a list")
        for entry in section["repositories"]:
            if not isinstance(entry, dict):
                raise DiscoveryError(f"{family}: catalog repository entry must be an object")
            identifier = entry.get("identifier")
            origin = entry.get("origin")
            if not isinstance(identifier, str) or not identifier or not isinstance(origin, str):
                raise DiscoveryError(f"{family}: each repository needs an identifier and origin")
            key = f"{family}/{identifier}"
            if key in projects:
                raise DiscoveryError(f"duplicate catalog project: {key}")
            parsed = urlsplit(origin)
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
                raise DiscoveryError(f"{key}: origin must be credential-free HTTPS")
            dependencies = entry.get("dependencies")
            if dependencies is not None and (
                not isinstance(dependencies, list)
                or any(not isinstance(dep, str) or not dep for dep in dependencies)
            ):
                raise DiscoveryError(f"{key}: dependencies must be a list of identifiers or null when unresolved")
            branch_groups = entry.get("branch_groups")
            if branch_groups is not None and (
                not isinstance(branch_groups, dict)
                or any(not isinstance(layer, str) or (branch is not None and not isinstance(branch, str))
                       for layer, branch in branch_groups.items())
            ):
                raise DiscoveryError(f"{key}: branch_groups must map layer names to branch names or null")
            dependency_profiles = entry.get("dependency_profiles", {})
            if not isinstance(dependency_profiles, dict) or any(
                not isinstance(layer, str) or not isinstance(edges, list)
                or any(not isinstance(edge, dict) or not isinstance(edge.get("source"), str) for edge in edges)
                for layer, edges in dependency_profiles.items()
            ):
                raise DiscoveryError(f"{key}: dependency_profiles must map layers to dependency edge lists")
            third_party_dependencies = entry.get("third_party_dependencies", [])
            if not isinstance(third_party_dependencies, list) or any(
                not isinstance(edge, dict) or not isinstance(edge.get("source"), str)
                for edge in third_party_dependencies
            ):
                raise DiscoveryError(f"{key}: third_party_dependencies must be dependency edge objects")
            project = {
                "origin": origin,
                "publisher": entry.get("publisher", family),
                "default_branch": entry.get("default_branch"),
                "dependencies": sorted(set(dependencies)) if dependencies is not None else None,
                "dependency_resolution": entry.get(
                    "dependency_resolution",
                    "provided-by-catalog" if dependencies is not None else "unresolved",
                ),
                "metadata_source": entry.get("metadata_source"),
                "branch_resolution": entry.get("branch_resolution"),
                "branch_groups": branch_groups,
                "dependency_profiles": dependency_profiles,
                "third_party_dependencies": third_party_dependencies,
            }
            if entry.get("lifecycle") is not None:
                project["lifecycle"] = entry["lifecycle"]
            projects[key] = project
    if not projects:
        raise DiscoveryError("catalog contains no projects")
    return {
        "schema_version": 1,
        "lane": "experimental-qt7-kde7-kf7",
        "catalog_sha256": catalog.get("catalog_sha256"),
        "projects": projects,
        "execution": {"discovery":"read-only","build":"disabled","staging":"disabled","publication":"disabled","deployment":"disabled","upstream_writes":"disabled"},
    }


def _read(path: str) -> dict[str, Any]:
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise DiscoveryError(f"{path}: JSON root must be an object")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    d = sub.add_parser("discover", help="read-only upstream ref discovery")
    d.add_argument("--config", default="config/kde-experimental-staging.json")
    d.add_argument("--output")
    c = sub.add_parser("catalog-config", help="derive a full discovery config from the authoritative Qt/KDE catalog")
    c.add_argument("--catalog", required=True)
    c.add_argument("--output", required=True)
    p = sub.add_parser("plan", help="create a deterministic plan from explicit pinned refs")
    p.add_argument("--discovery", required=True)
    p.add_argument("--selections", required=True)
    p.add_argument("--output")
    args = parser.parse_args(argv)
    try:
        if args.command == "discover":
            result = discover(_read(args.config))
        elif args.command == "catalog-config":
            result = config_from_catalog(_read(args.catalog))
        else:
            result = make_plan(_read(args.discovery), _read(args.selections))
        rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
        if args.output:
            Path(args.output).write_text(rendered, encoding="utf-8")
        else:
            sys.stdout.write(rendered)
    except (OSError, json.JSONDecodeError, DiscoveryError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
