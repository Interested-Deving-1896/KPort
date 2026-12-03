# KPort as a native KDE Discover backend

**Status: architecture contract / implementation not yet enabled.** This integration makes KPort itself a package-provider backend for KDE Discover. It is separate from packaging the Discover application or packaging the Discover fork.

## Product intent

KDE Discover remains the graphical frontend. KPort remains the authoritative package source, package metadata owner, dependency resolver, and transaction coordinator. A user should eventually be able to browse and search KPort packages in Discover, inspect package details and versions, and request install, update, or removal operations through the same KPort transaction path used by KPort's own CLI/UI.

The intended deliverable is a native Discover backend plugin plus a KPort-owned, narrow transaction interface. It is not a Discover fork, a PackageKit compatibility shim, or a second package manager.

## Component ownership

| Component | Responsibility |
|---|---|
| KDE Discover | Search/browse UI, package presentation, user intent, progress and error display |
| KPort Discover backend plugin | Translate Discover API calls to the typed KPort interface; map package state and transaction events |
| KPort transaction service/API | Authoritative package identity, repository policy, dependency/conflict resolution, authorization, transaction execution and recovery |
| Pacstall/pacscript layer | Build/install implementation invoked only by the KPort transaction engine under its controlled policy |
| KDE Neon editions | Decide whether the backend package is available in an edition; never enable it before qualification |

The plugin must not parse or execute pacscripts itself, scrape KPort's repository layout, or duplicate package/dependency policy.

## Proposed architecture

1. Discover loads a separately compiled KPort backend plugin using the supported Discover backend interface for the targeted Plasma/Discover version.
2. The plugin talks to a versioned local KPort service over a documented IPC boundary (prefer a D-Bus interface with typed methods and signals). A CLI adapter may be used for early contract tests only if it emits a strict machine-readable protocol and never accepts arbitrary shell fragments.
3. The service reads signed/verified KPort repository metadata and returns normalized package records.
4. Mutations are submitted as typed transaction requests. The KPort service performs authorization and delegates to the existing KPort transaction engine.
5. The service emits structured progress, cancellation, completion and failure events. Discover displays them; it does not decide how to perform package operations.

A direct plugin-to-pacscript execution path is explicitly prohibited.

## Versioned read API

The initial read-only API should expose:

- GetCapabilities — protocol version, supported operations, supported architectures/targets, and repository health.
- SearchPackages(query, filters, page_token) — bounded, paginated search.
- GetPackage(package_id, target) — canonical package identity, summary, description, version, origin, license, architecture, dependencies, installed state and provenance.
- GetUpdates(target, page_token) — packages for which KPort has a verified update candidate.
- GetRepositoryState — enabled/disabled state, metadata freshness, signature status and last successful refresh.

Package IDs must be stable and namespaced as `category/name`, matching KPort's `KCATEGORY` plus `pkgname` identity. The read adapter maps `pkgdesc` to the summary, `license` to a list of SPDX identifiers, and `depends` to package-name references; it must not source a pacscript to obtain display metadata. Results must include repository identity, immutable metadata revision, target compatibility and provenance. Search results are data only, never executable instructions. The initial response envelope and read-only result shapes are captured in [`schemas/discover-read-api-v1.schema.json`](schemas/discover-read-api-v1.schema.json). The schema is a contract artifact only: no running service, metadata adapter, or conformance-tested implementation is claimed.

## Typed transaction API

Mutating methods are unavailable until authentication/authorization, dependency resolution, rollback and audit requirements are implemented and tested.

The intended transaction model is:

- PlanTransaction(operation, package_ids, target) — returns a reviewable plan, dependency changes, conflicts, required privileges and a stable plan ID; performs no mutation.
- StartTransaction(plan_id, authorization) — accepts only a previously generated, unexpired plan and a narrowly scoped authorization decision.
- CancelTransaction(transaction_id) — requests cancellation at safe checkpoints; cancellation must not falsely report rollback if the underlying package operation is not reversible.
- GetTransaction(transaction_id) — returns durable state and structured result.
- Signals: TransactionProgress, TransactionFinished, TransactionFailed, and RepositoryStateChanged.

Supported operations are install, remove and update. Upgrade-all and bulk operations should be deferred until single-package transactions are proven. A dry-run/plan step is mandatory. The service must reject stale plans, unknown package IDs, unsupported targets, untrusted metadata, and requests outside the caller's authorization.

## Security requirements

- Use authenticated local IPC and per-user authorization; require explicit privilege escalation through the platform's supported authorization mechanism.
- Keep privileged execution in a small KPort-owned service boundary. Never run the Discover frontend or plugin as root.
- Do not use shell execution, concatenate user input into commands, or accept arbitrary command/argument payloads from repository metadata.
- Treat pacscripts, build scripts, package metadata, icons, descriptions and remote repository responses as untrusted input.
- Verify repository signatures and content digests before presenting packages as trusted or allowing a plan to be executed.
- Apply target/architecture compatibility checks before planning a transaction.
- Serialize conflicting transactions and enforce locks, timeouts, cancellation checkpoints and crash recovery.
- Record auditable transaction IDs, caller identity, package IDs, metadata revision, authorization result and outcome without logging secrets.
- Keep read-only operations available independently from mutation capability.
- Fail closed if the service is missing, the protocol version is incompatible, repository trust is invalid, or authorization cannot be established.

## Compatibility and packaging

The plugin must be built against the actual Discover/KF6 API version supplied by each supported KDE Neon target. Do not assume one binary works across all Plasma/Discover releases. Keep the backend disabled by default until the package is available from a verified KPort artifact and passes install/upgrade/remove tests.

The backend package should have a distinct package identity and file ownership from the distro-provided Discover backends. It must coexist with PackageKit, Flatpak and Snap backends; it must not replace or shadow them. Edition manifests may record the backend as optional metadata, but the current edition build scripts must not install it merely because metadata exists.

## Delivery phases and exit criteria

1. **Contract (this PR):** document ownership, API shape, trust boundaries, transaction semantics and non-goals.
2. **KPort service audit:** map current package/index/transaction capabilities; identify missing APIs; do not claim service capabilities that do not exist.
3. **Read-only prototype:** implement capability discovery, repository health, search and package details; validate the schema with positive and negative fixtures and add protocol conformance tests before a service is exposed.
4. **Transaction planning:** implement dry-run plans, dependency/conflict evidence and authorization preflight; no package mutation yet.
5. **Controlled transactions:** add install/update/remove through the existing KPort engine, with cancellation checkpoints, audit events, rollback/recovery tests and disposable-target integration tests.
6. **Discover plugin:** implement and test the native backend against the supported Discover API matrix.
7. **Neon integration:** add an opt-in backend package record only after reproducible packaging, signature/checksum verification, install/upgrade/remove tests, and booted Plasma session tests.
8. **Promotion:** enable only after all required CI, security, compatibility and end-to-end tests pass. Keep distro Discover backends and edition defaults intact.

## Explicit non-goals

- Replacing KDE Discover or forking it solely to add KPort support.
- Replacing PackageKit, Flatpak or Snap backends.
- Executing pacscripts from the Discover plugin.
- Treating package search results as authorization to install.
- Enabling transactions before the KPort service has a reviewed privilege boundary.
- Enabling the backend by default in any KDE Neon edition before qualification.

## Current capability state

| Capability | State |
|---|---|
| KPort identified as Discover package provider | Proposed |
| Native Discover plugin | Not implemented |
| Stable KPort read API | Not yet demonstrated |
| Versioned local transaction service | Not yet demonstrated |
| Read-only backend | Not implemented |
| Transaction planning / authorization / recovery | Not implemented |
| Package mutation through Discover | Disabled |
| KDE Neon edition inclusion | Optional metadata only; disabled |

KPort remains the package source of truth. Discover is a frontend client, and the KPort backend is the adapter that connects the two without moving package-manager authority into Discover.
