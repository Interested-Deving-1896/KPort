"""Build deterministic, provenance-preserving Qt and KDE source catalogs.

KDE project records are read from the upstream Invent repository archive.
"""
from __future__ import annotations

import argparse
import configparser
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

KDE_PROJECTS_URL = "https://invent.kde.org/sysadmin/repo-metadata"
KDE_PROJECTS_ARCHIVE_URL = "https://invent.kde.org/api/v4/projects/sysadmin%2Frepo-metadata/repository/archive.tar.gz?sha=master"
QT_SUPERMODULE_GITMODULES_URL = "https://raw.githubusercontent.com/qt/qt5/dev/.gitmodules"
QT_SUPERMODULE_ORIGIN = "https://code.qt.io/qt/qt5.git"
QT_MODULE_PREFIX = "https://code.qt.io/qt/"


class CatalogError(ValueError):
    """Invalid or incomplete upstream catalog metadata."""


def _valid_identifier(value: str) -> bool:
    return bool(value and not value.startswith("/") and ".." not in value.split("/") and re.fullmatch(r"[A-Za-z0-9_.+/-]+", value))


def _validate_https_origin(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc:
        raise CatalogError(f"upstream origin must be HTTPS: {value!r}")
    return value


def _yaml_scalar(text: str, key: str) -> str | None:
    match = re.search(r"^" + re.escape(key) + r":\\s*([^\\n#]+)", text, re.MULTILINE)
    if not match:
        return None
    return match.group(1).strip().strip(chr(34) + chr(39))


def parse_kde_projects(payload: Any) -> list[dict[str, Any]]:
    """Parse KDE repo-metadata project records; legacy JSON is accepted for fixtures."""
    entries: dict[str, dict[str, Any]] = {}
    if isinstance(payload, list):
        for project in payload:
            if not isinstance(project, dict):
                raise CatalogError("KDE project entry must be an object")
            identifier = project.get("identifier")
            if not isinstance(identifier, str) or not _valid_identifier(identifier):
                raise CatalogError(f"invalid KDE project identifier: {identifier!r}")
            if identifier in entries:
                raise CatalogError(f"duplicate KDE project identifier: {identifier}")
            dependencies = project.get("dependencies", [])
            if not isinstance(dependencies, list) or any(not isinstance(dep, str) or not _valid_identifier(dep) for dep in dependencies):
                raise CatalogError(f"{identifier}: dependencies must be project identifiers")
            branch = project.get("default_branch")
            if branch is not None and (not isinstance(branch, str) or not branch.strip()):
                raise CatalogError(f"{identifier}: invalid default branch")
            repopath = project.get("repopath") or identifier
            entries[identifier] = {
                "publisher": "KDE", "identifier": identifier,
                "origin": _validate_https_origin(f"https://invent.kde.org/{repopath}.git"),
                "default_branch": branch,
                "branch_resolution": "kde-repo-metadata-branch-groups",
                "dependencies": sorted(set(dependencies)),
                "metadata_source": KDE_PROJECTS_URL,
            }
        return [entries[key] for key in sorted(entries)]
    if not isinstance(payload, dict) or not payload:
        raise CatalogError("KDE project metadata must be a non-empty object or legacy JSON array")
    for archive_path, metadata in payload.items():
        repopath = _yaml_scalar(metadata, "repopath")
        lifecycle = _yaml_scalar(metadata, "lifecycle")
        active = _yaml_scalar(metadata, "repoactive")
        if not repopath or lifecycle in ("unmaintained", "retired") or active == "false":
            continue
        if not _valid_identifier(repopath):
            raise CatalogError(f"invalid KDE repository path: {repopath!r}")
        identifier = _yaml_scalar(metadata, "identifier") or repopath.rsplit("/", 1)[-1]
        if not _valid_identifier(identifier) or identifier in entries:
            raise CatalogError(f"invalid or duplicate KDE project identifier: {identifier!r}")
        entries[identifier] = {
            "publisher": "KDE",
            "identifier": identifier,
            "origin": _validate_https_origin(f"https://invent.kde.org/{repopath}.git"),
            "default_branch": None,
            "branch_resolution": "kde-repo-metadata-branch-groups",
            "dependencies": [],
            "lifecycle": lifecycle or "unspecified",
            "metadata_source": KDE_PROJECTS_URL,
            "metadata_path": archive_path,
        }
    if not entries:
        raise CatalogError("KDE archive contained no active project metadata records")
    return [entries[key] for key in sorted(entries)]


def parse_kde_archive(archive_bytes: bytes) -> list[dict[str, Any]]:
    """Extract metadata.yaml records from the upstream repo-metadata archive."""
    records = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as archive:
            for member in archive.getmembers():
                if not member.isfile() or not member.name.endswith("/metadata.yaml"):
                    continue
                if "/projects-invent/" not in member.name:
                    continue
                stream = archive.extractfile(member)
                if stream is None:
                    continue
                records[member.name] = stream.read().decode("utf-8")
    except (tarfile.TarError, UnicodeError) as exc:
        raise CatalogError(f"invalid KDE repo-metadata archive: {exc}") from exc
    return parse_kde_projects(records)


def fetch_kde_projects() -> list[dict[str, Any]]:
    import urllib.request
    request = urllib.request.Request(KDE_PROJECTS_ARCHIVE_URL, headers={"User-Agent": "KPort-Upstream-Catalog/1"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return parse_kde_archive(response.read())

