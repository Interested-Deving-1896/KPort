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
        ref = requested.get("ref")
        compatibility = requested.get("compatibility")
        if not isinstance(ref, str) or not ref:
            raise DiscoveryError(f"{name}: an exact upstream ref is required")
        match = next((item for item in projects[name].get("refs", []) if item["ref"] == ref), None)
        if match is None:
            raise DiscoveryError(f"{name}: selected ref was not discovered upstream")
        if not isinstance(compatibility, dict) or compatibility.get("verified") is not True or not compatibility.get("evidence"):
            raise DiscoveryError(f"{name}: explicit compatibility evidence is required")
        pins[name] = {
            "origin": projects[name]["origin"],
            "ref": match["ref"],
            "sha": match["sha"],
            "availability": match["state"],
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
    p = sub.add_parser("plan", help="create a deterministic plan from explicit pinned refs")
    p.add_argument("--discovery", required=True)
    p.add_argument("--selections", required=True)
    p.add_argument("--output")
    args = parser.parse_args(argv)
    try:
        if args.command == "discover":
            result = discover(_read(args.config))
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
