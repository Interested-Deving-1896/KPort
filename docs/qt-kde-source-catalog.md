# Authoritative Qt and KDE source catalogs

KPort is extending its daily ref monitor with two independent upstream catalogs:

- **KDE:** the upstream KDE Invent `sysadmin/repo-metadata` repository archive, reading each active `projects-invent/**/metadata.yaml` record. The archive is fetched directly from Invent's GitLab API; the GitHub mirror is not treated as authoritative., parsed using the same project identifiers, default branches and dependency declarations consumed by KPort's existing KDE project reader.
- **Qt:** the Qt supermodule `.gitmodules` metadata, read from Qt's official GitHub mirror while preserving canonical `code.qt.io` module origins, which enumerates Qt submodule repositories and their source paths.

Run:

```bash
python3 scripts/build_qt_kde_source_catalog.py --output qt-kde-source-catalog.json
```

For offline tests, supply `--kde-archive` (a repo-metadata tar.gz fixture) or `--kde-json` and `--qt-gitmodules` fixtures. The generated catalog keeps Qt and KDE separate, preserves KDE dependency declarations, normalizes HTTPS origins, records metadata source provenance, and produces a deterministic content hash for a fixed observation timestamp.

This catalog is a source inventory, not a compatibility matrix. It does not assert that a Qt major release is compatible with any KDE Frameworks, Plasma, KDE Gear, distribution, architecture, ABI, or toolchain version. The ref monitor must poll each catalog entry independently. Compatibility must be established later from upstream release metadata, dependency constraints and actual qualification evidence.

The catalog generator is read-only. It does not fetch full source trees, build packages, publish artifacts, or deploy systems. The current Qt/KDE pilot monitor remains available as a bounded smoke test until the full catalog has passed validation and operational load limits have been established.

The KDE project metadata repository stores per-project `metadata.yaml` records under `projects-invent/`; it is not a single `projects-invent.json` file. The archive parser reflects that repository layout. A missing or unavailable Invent archive is a hard failure and must never silently fall back to a partial mirror.
