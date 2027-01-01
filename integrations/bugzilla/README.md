# Bugzilla maintenance integration

KPort consumes FSA's provider-neutral Bugzilla maintenance recommendations to
improve KDE Neon package triage and release engineering. This is an optional
integration; KPort package installation, dependency resolution, and builds must
not depend on Bugzilla availability.

## KPort use cases

- Associate package definitions and generated pacscripts with upstream
  Bugzilla reports using explicit issue IDs and canonical URLs.
- Correlate reported product/version/platform with KPort's package source,
  Neon edition, Ubuntu base, architecture, and package build metadata.
- Flag reports that may need maintainer review when package support has changed.
- Surface crash/wishlist/duplicate signals as triage hints, never as automatic
  package or issue mutations.
- Link CI build failures and package regressions to existing issue records.

## Boundaries

- Read-only ingestion and offline recommendation rendering only.
- No Bugzilla API key in package manifests, generated pacscripts, build logs,
  containers, or public artifacts.
- No automatic bug closure, severity/priority changes, comments, assignments,
  or package publication based on bot output.
- Support status comes from KPort's versioned edition/package support matrix,
  not from a global Plasma version assumption.
- A missing, stale, or unavailable Bugzilla service must not block package
  builds or repository synchronization.

The FSA engine contract and policy are documented in
https://github.com/Interested-Deving-1896/fork-sync-all/tree/main/engines/bugzilla-maintenance.


## FSA transport contract

FSA's optional REST adapter is GET-only (search, report, history, comments),
requires HTTPS and an explicit host allowlist, refuses redirects, and reads
its API key only from the runtime environment. KPort must consume normalized
records or recommendations; it must not embed credentials or call Bugzilla
from package build scripts. Adapter use remains opt-in and must not gate builds.
