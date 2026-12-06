"""Build deterministic, provenance-preserving Qt and KDE source catalogs."""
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

KDE_PROJECTS_URL = "https://invent.kde.org/sysadmin/repo-metadata/-/raw/master/projects-invent.json"
QT_SUPERMODULE_GITMODULES_URL = "https://code.qt.io/cgit/qt/qt5.git/plain/.gitmodules?h=dev"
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


def parse_kde_projects(payload: Any) -> list[dict[str, Any]]:
    if not isinstance(payload, list):
        raise CatalogError("KDE projects metadata must be a JSON array")
    entries: dict[str, dict[str, Any]] = {}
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
        branch = project.get("default_branch") or "master"
        if not isinstance(branch, str) or not branch.strip():
            raise CatalogError(f"{identifier}: invalid default branch")
        origin = _validate_https_origin(f"https://invent.kde.org/{identifier}.git")
        entries[identifier] = {
            "publisher": "KDE",
            "identifier": identifier,
            "origin": origin,
            "default_branch": branch,
            "dependencies": sorted(set(dependencies)),
            "description": project.get("description", ""),
            "metadata_source": KDE_PROJECTS_URL,
        }
    return [entries[key] for key in sorted(entries)]


def resolve_qt_module_origin(raw_url: str, module_name: str) -> str:
    if not isinstance(raw_url, str) or not raw_url.strip():
        raise CatalogError(f"{module_name}: missing Qt submodule URL")
    if raw_url.startswith("https://"):
        return _validate_https_origin(raw_url)
    # Qt's supermodule uses sibling-relative module paths. Normalize those
    # against the documented Qt Git host/module namespace, never a caller URL.
    if raw_url.startswith(("../", "./")):
        candidate = raw_url.rstrip("/").split("/")[-1]
        if not candidate:
            raise CatalogError(f"{module_name}: invalid relative Qt submodule URL")
        expected = module_name + ".git"
        if candidate not in (module_name, expected):
            raise CatalogError(f"{module_name}: relative Qt URL does not identify its declared module")
        if not candidate.endswith(".git"):
            candidate += ".git"
        return _validate_https_origin(QT_MODULE_PREFIX + candidate)
    raise CatalogError(f"{module_name}: unsupported Qt submodule URL {raw_url!r}")


def parse_qt_gitmodules(text: str) -> list[dict[str, Any]]:
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read_string(text)
    except configparser.Error as exc:
        raise CatalogError(f"invalid Qt .gitmodules: {exc}") from exc
    entries = {}
    for section in parser.sections():
        if not section.startswith('submodule "'):
            continue
        name = section[len('submodule "'):-1] if section.endswith('"') else ""
        if not name or not _valid_identifier(name) or "/" in name:
            raise CatalogError(f"invalid Qt submodule name: {name!r}")
        if name in entries:
            raise CatalogError(f"duplicate Qt submodule name: {name}")
        path = parser.get(section, "path", fallback="").strip()
        raw_url = parser.get(section, "url", fallback="").strip()
        if not path or not _valid_identifier(path):
            raise CatalogError(f"{name}: invalid Qt submodule path")
        entries[name] = {
            "publisher": "The Qt Project",
            "identifier": name,
            "path": path,
            "origin": resolve_qt_module_origin(raw_url, name),
            "default_branch": "dev",
            "dependencies": [],
            "metadata_source": QT_SUPERMODULE_GITMODULES_URL,
            "metadata_supermodule": QT_SUPERMODULE_ORIGIN,
        }
    if not entries:
        raise CatalogError("Qt .gitmodules contained no submodule entries")
    return [entries[key] for key in sorted(entries)]


def build_catalog(kde_payload: Any, qt_gitmodules: str, observed_at: str | None = None) -> dict[str, Any]:
    kde = parse_kde_projects(kde_payload)
    qt = parse_qt_gitmodules(qt_gitmodules)
    body = {
        "schema_version": 1,
        "observed_at": observed_at or dt.datetime.now(dt.timezone.utc).isoformat(),
        "catalogs": {
            "qt": {"source": QT_SUPERMODULE_GITMODULES_URL, "repository_count": len(qt), "repositories": qt},
            "kde": {"source": KDE_PROJECTS_URL, "repository_count": len(kde), "repositories": kde},
        },
        "policy": {
            "upstream_writes_enabled": False,
            "compatibility_inferred": False,
            "build_enabled": False,
            "publication_enabled": False,
            "deployment_enabled": False,
        },
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    body["catalog_sha256"] = hashlib.sha256(canonical).hexdigest()
    return body


def fetch_text(url: str) -> str:
    import urllib.request
    request = urllib.request.Request(url, headers={"User-Agent": "KPort-Upstream-Catalog/1"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kde-json", help="local KDE projects-invent.json fixture; fetch upstream when omitted")
    parser.add_argument("--qt-gitmodules", help="local Qt .gitmodules fixture; fetch upstream when omitted")
    parser.add_argument("--output", default="qt-kde-source-catalog.json")
    args = parser.parse_args(argv)
    try:
        kde_raw = Path(args.kde_json).read_text(encoding="utf-8") if args.kde_json else fetch_text(KDE_PROJECTS_URL)
        qt_raw = Path(args.qt_gitmodules).read_text(encoding="utf-8") if args.qt_gitmodules else fetch_text(QT_SUPERMODULE_GITMODULES_URL)
        catalog = build_catalog(json.loads(kde_raw), qt_raw)
        Path(args.output).write_text(json.dumps(catalog, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Qt repositories: {catalog['catalogs']['qt']['repository_count']}")
        print(f"KDE repositories: {catalog['catalogs']['kde']['repository_count']}")
        print(f"Catalog SHA-256: {catalog['catalog_sha256']}")
    except (OSError, UnicodeError, json.JSONDecodeError, CatalogError) as exc:
        print(f"catalog generation failed: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
