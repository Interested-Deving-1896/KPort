"""Build deterministic, provenance-preserving Qt and KDE source catalogs."""
from __future__ import annotations

import argparse
import configparser
import datetime as dt
import hashlib
import io
import json
import re
import sys
import tarfile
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
    match = re.search(r"^" + re.escape(key) + r":\s*([^\n#]+)", text, re.MULTILINE)
    if not match:
        return None
    return match.group(1).strip().strip(chr(34) + chr(39))


def parse_kde_projects(payload: Any) -> list[dict[str, Any]]:
    """Parse KDE repo-metadata records or legacy JSON fixtures."""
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
            if not _valid_identifier(repopath):
                raise CatalogError(f"{identifier}: invalid repository path")
            entries[identifier] = {
                "publisher": "KDE",
                "identifier": identifier,
                "origin": _validate_https_origin(f"https://invent.kde.org/{repopath}.git"),
                "default_branch": branch,
                "branch_resolution": "kde-repo-metadata-branch-groups",
                "dependencies": sorted(set(dependencies)),
                "metadata_source": KDE_PROJECTS_URL,
            }
        return [entries[key] for key in sorted(entries)]
    if not isinstance(payload, dict) or not payload:
        raise CatalogError("KDE project metadata must be a non-empty mapping or legacy JSON array")
    for archive_path, metadata in payload.items():
        if not isinstance(metadata, str):
            raise CatalogError(f"{archive_path}: metadata content must be text")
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
            "dependencies": None,
            "dependency_resolution": "not-collected-from-project-metadata",
            "lifecycle": lifecycle or "unspecified",
            "metadata_source": KDE_PROJECTS_URL,
            "metadata_path": archive_path,
        }
    if not entries:
        raise CatalogError("KDE archive contained no active project metadata records")
    return [entries[key] for key in sorted(entries)]


def parse_kde_archive(archive_bytes: bytes) -> list[dict[str, Any]]:
    """Extract per-project metadata.yaml files from the upstream repo-metadata archive."""
    records: dict[str, str] = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as archive:
            for member in archive.getmembers():
                if not member.isfile() or not member.name.endswith("/metadata.yaml"):
                    continue
                if "/projects-invent/" not in member.name:
                    continue
                stream = archive.extractfile(member)
                if stream is not None:
                    records[member.name] = stream.read().decode("utf-8")
    except (tarfile.TarError, UnicodeError) as exc:
        raise CatalogError(f"invalid KDE repo-metadata archive: {exc}") from exc
    return parse_kde_projects(records)


def fetch_kde_projects() -> list[dict[str, Any]]:
    import urllib.request
    request = urllib.request.Request(KDE_PROJECTS_ARCHIVE_URL, headers={"User-Agent": "KPort-Upstream-Catalog/1"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return parse_kde_archive(response.read())


def resolve_qt_module_origin(raw_url: str, module_name: str) -> str:
    if not isinstance(raw_url, str) or not raw_url.strip():
        raise CatalogError(f"{module_name}: missing Qt submodule URL")
    if raw_url.startswith("https://"):
        return _validate_https_origin(raw_url)
    if raw_url.startswith(("../", "./")):
        candidate = raw_url.rstrip("/").split("/")[-1]
        if candidate not in (module_name, module_name + ".git"):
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
            "dependencies": None,
            "dependency_resolution": "not-provided-by-gitmodules",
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
    parser.add_argument("--kde-json", help="local legacy JSON fixture")
    parser.add_argument("--kde-archive", help="local upstream repo-metadata tar.gz fixture")
    parser.add_argument("--qt-gitmodules", help="local Qt .gitmodules fixture")
    parser.add_argument("--output", default="qt-kde-source-catalog.json")
    args = parser.parse_args(argv)
    try:
        if args.kde_archive:
            kde_projects = parse_kde_archive(Path(args.kde_archive).read_bytes())
        elif args.kde_json:
            kde_projects = parse_kde_projects(json.loads(Path(args.kde_json).read_text(encoding="utf-8")))
        else:
            kde_projects = fetch_kde_projects()
        qt_raw = Path(args.qt_gitmodules).read_text(encoding="utf-8") if args.qt_gitmodules else fetch_text(QT_SUPERMODULE_GITMODULES_URL)
        catalog = build_catalog(kde_projects, qt_raw)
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
