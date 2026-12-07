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
            dependencies = project.get("dependencies")
            if dependencies is not None and (
                not isinstance(dependencies, list)
                or any(not isinstance(dep, str) or not _valid_identifier(dep) for dep in dependencies)
            ):
                raise CatalogError(f"{identifier}: dependencies must be project identifiers or null")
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
                "dependencies": sorted(set(dependencies)) if dependencies is not None else None,
                "dependency_resolution": project.get(
                    "dependency_resolution",
                    "provided-by-catalog" if dependencies is not None else "not-collected-from-project-metadata",
                ),
                "metadata_source": project.get("metadata_source", KDE_PROJECTS_URL),
                "branch_resolution": project.get("branch_resolution", "kde-repo-metadata-branch-groups"),
                "branch_groups": project.get("branch_groups"),
                "dependency_profiles": project.get("dependency_profiles", {}),
                "third_party_dependencies": project.get("third_party_dependencies", []),
                "lifecycle": project.get("lifecycle"),
                "metadata_path": project.get("metadata_path"),
                "repository_path": project.get("repository_path", repopath),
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
            "repository_path": repopath,
        }
    if not entries:
        raise CatalogError("KDE archive contained no active project metadata records")
    return [entries[key] for key in sorted(entries)]


def _parse_branch_groups_yaml(text: str) -> dict[str, Any]:
    """Parse KDE's simple branch-groups YAML mapping without a runtime YAML dependency."""
    result: dict[str, Any] = {"layers": [], "groups": {}}
    section = None
    current_group = None
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        value = line.strip()
        if indent == 0:
            if value not in ("layers:", "groups:"):
                raise CatalogError(f"unsupported branch-groups.yaml syntax on line {number}: {value!r}")
            section = value[:-1]
            current_group = None
            continue
        if section == "layers":
            if indent != 2 or not value.startswith("- "):
                raise CatalogError(f"invalid branch-groups layer on line {number}")
            layer = value[2:].strip().strip("'").strip('"')
            if not layer or layer in result["layers"]:
                raise CatalogError(f"invalid or duplicate branch-group layer on line {number}")
            result["layers"].append(layer)
            continue
        if section == "groups":
            if indent == 2 and value.endswith(":"):
                current_group = value[:-1].strip().strip("'").strip('"')
                if not current_group or current_group in result["groups"]:
                    raise CatalogError(f"invalid or duplicate branch-group path on line {number}")
                result["groups"][current_group] = {}
                continue
            if indent == 4 and current_group and ":" in value:
                layer, branch = value.split(":", 1)
                layer = layer.strip().strip("'").strip('"')
                branch = branch.strip().strip("'").strip('"')
                if not layer or not branch or layer in result["groups"][current_group]:
                    raise CatalogError(f"invalid branch-group mapping on line {number}")
                result["groups"][current_group][layer] = branch
                continue
        raise CatalogError(f"unexpected branch-groups.yaml structure on line {number}")
    if section is None or not result["layers"] or not isinstance(result["groups"], dict):
        raise CatalogError("branch-groups.yaml must contain non-empty layers and groups sections")
    return result


def _resolve_kde_branch(repopath: str, layer: str, branch_groups: Any) -> str | None:
    """Resolve a repository path using KDE repo-metadata branch-groups.yaml semantics."""
    if not isinstance(branch_groups, dict):
        return None
    groups = branch_groups.get("groups", {})
    if not isinstance(groups, dict):
        raise CatalogError("KDE branch-groups.yaml groups must be a mapping")
    exact = groups.get(repopath)
    if isinstance(exact, dict) and isinstance(exact.get(layer), str):
        return exact[layer]
    prefixes = sorted(
        (key for key in groups if isinstance(key, str) and key.endswith("*")),
        key=len,
        reverse=True,
    )
    for wildcard in prefixes:
        if repopath.startswith(wildcard[:-1]):
            value = groups[wildcard].get(layer) if isinstance(groups[wildcard], dict) else None
            if isinstance(value, str) and value:
                return value
    return None


def _parse_dependency_file(text: str, project_by_short_name: dict[str, str]) -> dict[str, list[dict[str, Any]]]:
    """Parse KDE Builder's pseudo-Makefile dependency syntax without losing branch selectors."""
    atom = re.compile(
        r"([^\[:\s]+)\s*(?:\[([^]:\s]+)\])?\s*:\s*([^\s\[]+)(?:\s*\[([^\]\s]+)\])?$"
    )
    result: dict[str, list[dict[str, Any]]] = {}
    for number, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        match = atom.fullmatch(line)
        if not match:
            raise CatalogError(f"invalid KDE dependency declaration on line {number}: {line!r}")
        dependent_path, dependent_branch, source_token, source_branch = match.groups()
        dependent = dependent_path.rsplit("/", 1)[-1]
        source_is_exclusion = source_token.startswith("-")
        source_path = source_token.removeprefix("-")
        source = source_path.rsplit("/", 1)[-1]
        identifier = project_by_short_name.get(dependent)
        if identifier is None:
            continue
        entry = {
            "project": project_by_short_name.get(source),
            "source": source,
            "source_path": source_path,
            "branch": source_branch or None,
            "dependent_branch": dependent_branch or None,
            "excluded": source_is_exclusion,
            "kind": "kde" if source in project_by_short_name else "external-or-unresolved",
        }
        result.setdefault(identifier, []).append(entry)
    for entries in result.values():
        entries.sort(key=lambda item: (item["source_path"], item["dependent_branch"] or "", item["branch"] or "", item["excluded"]))
    return result


def parse_kde_archive(archive_bytes: bytes) -> list[dict[str, Any]]:
    """Extract project, branch-group and dependency metadata from the official repo-metadata archive."""
    records: dict[str, str] = {}
    auxiliary: dict[str, str] = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as archive:
            for member in archive.getmembers():
                if not member.isfile():
                    continue
                if not (
                    member.name.endswith("/metadata.yaml")
                    or member.name.endswith("/branch-groups.yaml")
                    or "/kde-dependencies/" in member.name
                ):
                    continue
                stream = archive.extractfile(member)
                if stream is None:
                    continue
                text = stream.read().decode("utf-8")
                if "/projects-invent/" in member.name and member.name.endswith("/metadata.yaml"):
                    records[member.name] = text
                else:
                    auxiliary[member.name.rsplit("/", 1)[-1]] = text
    except (tarfile.TarError, UnicodeError) as exc:
        raise CatalogError(f"invalid KDE repo-metadata archive: {exc}") from exc

    projects = parse_kde_projects(records)
    branch_groups_text = auxiliary.get("branch-groups.yaml")
    branch_groups = None
    if branch_groups_text is not None:
        branch_groups = _parse_branch_groups_yaml(branch_groups_text)

    project_by_short_name: dict[str, str] = {}
    ambiguous_names: set[str] = set()
    for project in projects:
        short = project["identifier"].rsplit("/", 1)[-1]
        if short in project_by_short_name:
            ambiguous_names.add(short)
        project_by_short_name[short] = project["identifier"]
    for short in ambiguous_names:
        project_by_short_name.pop(short, None)

    third_party_text = auxiliary.get("third-party-dependencies", "")
    third_party = _parse_dependency_file(third_party_text, project_by_short_name) if third_party_text else {}
    layers = branch_groups.get("layers", []) if isinstance(branch_groups, dict) else []
    for project in projects:
        project["branch_groups"] = {}
        if isinstance(branch_groups, dict):
            for layer in layers:
                if isinstance(layer, str):
                    project["branch_groups"][layer] = _resolve_kde_branch(
                        project["repository_path"], layer, branch_groups
                    )
        project["dependency_profiles"] = {}
        for layer in layers:
            if not isinstance(layer, str):
                continue
            dependency_text = auxiliary.get(f"kde-dependencies-{layer}")
            if dependency_text is not None:
                parsed = _parse_dependency_file(dependency_text, project_by_short_name)
                project["dependency_profiles"][layer] = parsed.get(project["identifier"], [])
        project["third_party_dependencies"] = third_party.get(project["identifier"], [])
        if project["dependency_profiles"]:
            project["dependency_resolution"] = "branch-group-profiles-ingested"
        elif layers:
            project["dependency_resolution"] = "branch-groups-known-dependencies-unavailable"
        project["branch_group_source"] = "branch-groups.yaml" if branch_groups is not None else None
        project["dependency_source"] = "kde-dependencies/" if any(
            name.startswith("kde-dependencies-") for name in auxiliary
        ) else None
    return projects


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
