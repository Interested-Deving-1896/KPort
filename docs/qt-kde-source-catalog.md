# Authoritative Qt and KDE source catalogs

KPort is extending its daily ref monitor with two independent upstream catalogs:

- **KDE:** the upstream KDE Invent `sysadmin/repo-metadata` repository archive, reading each active `projects-invent/**/metadata.yaml` record. The archive is fetched directly from Invent's GitLab API; the GitHub mirror is not treated as authoritative. These records establish repository identity, path and lifecycle, but do not by themselves resolve branch groups or project dependencies.
- **Qt:** the Qt supermodule `.gitmodules` metadata, read from Qt's official GitHub mirror while preserving canonical `code.qt.io` module origins, which enumerates Qt submodule repositories and their source paths.

Run:

```bash
python3 scripts/build_qt_kde_source_catalog.py --output qt-kde-source-catalog.json
```

For offline tests, supply `--kde-archive` (a repo-metadata tar.gz fixture) or `--kde-json` and `--qt-gitmodules` fixtures. The generated catalog keeps Qt and KDE separate, normalizes HTTPS origins, records metadata source provenance, and produces a deterministic content hash for a fixed observation timestamp. Dependency values are `null` with an explicit unresolved status when the selected source metadata does not provide them; an unknown dependency graph must never be represented as an empty dependency list.

This catalog is a source inventory, not a compatibility matrix. It does not assert that a Qt major release is compatible with any KDE Frameworks, Plasma, KDE Gear, distribution, architecture, ABI, or toolchain version. The ref monitor must poll each catalog entry independently. Compatibility must be established later from upstream release metadata, dependency constraints and actual qualification evidence.

The catalog generator is read-only. It does not fetch full source trees, build packages, publish artifacts, or deploy systems. The current Qt/KDE pilot monitor remains available as a bounded smoke test until the full catalog has passed validation and operational load limits have been established.

The KDE project metadata repository stores per-project `metadata.yaml` records under `projects-invent/`; it is not a single `projects-invent.json` file. The current parser intentionally does not claim to ingest branch-group or dependency data: KDE's developer documentation identifies additional `i18n.json`, branch-group and dependency metadata as separate inputs. Those sources must be joined and validated before this inventory can be treated as a complete build graph. See the [KDE release metadata guidance](https://develop.kde.org/docs/getting-started/add-project/release/) and [KDE Builder metadata documentation](https://kde-builder.kde.org/en/getting-started/building-and-troubleshooting.html). A missing or unavailable Invent archive is a hard failure and must never silently fall back to a partial mirror.
