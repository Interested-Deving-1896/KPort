# Repository availability and recovery contract

**Status:** design contract only; monitoring and runtime enforcement are not implemented.

## Why this exists

The supplied KDE Discuss and Reddit links are community reliability signals concerning KDE Neon repository availability. Accessible related reports describe recurring HTTP 502 gateway errors, transient missing-Release-file messages, metadata-size mismatches during repository synchronization, and architecture-specific build/package delays. These reports do not establish a single root cause or an upstream service-level commitment.

References supplied for this assessment:
- https://discuss.kde.org/t/kde-neon-repos-down-again/52908
- https://discuss.kde.org/t/kde-neon-repos-down-again/52908/10
- https://www.reddit.com/r/kdeneon/s/P3qrfwdDp3j
- https://www.reddit.com/r/kde/s/RLBabtDp3j

The exact supplied Discuss topic and Reddit short links could not all be independently retrieved during this change. They are retained as user-provided references, not treated as verified incident telemetry.

## KPort ownership and scope

KPort is a Pacstall-backed, Portage-inspired package and overlay system. It must distinguish three availability domains:

1. **KPort Git overlay/source availability:** whether a configured overlay or source repository can be fetched and whether its pinned revision is available.
2. **KDE Neon binary/archive availability:** whether the configured Neon archive provides authenticated package indexes and package payloads for a particular suite, component, and architecture.
3. **Package/build availability:** whether a package candidate, its exact dependency closure, and architecture-specific artifacts are available and qualified.

A healthy Git remote does not prove the Neon binary archive is healthy. A reachable archive endpoint does not prove that indexes are current, signed, internally consistent, or complete for the requested architecture. AppStream or cached-catalogue presence does not prove that the package and dependency closure are currently downloadable.

## Required health states

| State | Meaning | Permitted behavior |
|---|---|---|
| healthy | Endpoint responds and required metadata passes integrity/freshness checks | Normal read-only discovery and qualified operations |
| degraded | Transient transport or partial-service failure; integrity is not disproven | Show warning; bounded retry of idempotent reads |
| unavailable | Endpoint cannot be reached or returns transient gateway/server failure | Preserve cached catalogue as visibly stale; do not claim current availability |
| stale | Last-known metadata exceeds configured freshness policy | Clearly labelled inspection only; block freshness-dependent decisions |
| inconsistent | Indexes, Release metadata, hashes, sizes, or snapshot identity disagree | Reject affected snapshot; do not merge partial metadata |
| untrusted | Signature, signer, digest, origin, or trust policy validation fails | Fail closed; no fallback or package operation |

Transport status and trust status must remain separate. HTTP 404/502 or a missing Release response is not by itself proof that an upstream suite was intentionally removed. Signature or digest failure is not a transient availability condition.

## Retry, cache, and fallback rules

- Retry only idempotent read operations. Use bounded exponential backoff with jitter, honour valid Retry-After responses, and impose an overall deadline.
- Apply a circuit breaker per endpoint and record endpoint, request class, timestamp, response class, and retry outcome without storing credentials.
- Keep last-known-good metadata for diagnostics and read-only catalogue display, with retrieval time, source identity, suite, component, architecture, and digest. Label it stale whenever freshness cannot be established.
- Never use stale or partially downloaded metadata to authorize dependency resolution, upgrades, installation, or a claim that a package is currently downloadable.
- Do not silently switch a Neon source to an arbitrary mirror, another suite, channel, or Ubuntu base. A future fallback is allowed only when explicitly configured and independently authenticated and proven equivalent for origin, suite, component, architecture, snapshot, and signing policy.
- A transport retry must never weaken APT Release/InRelease signature verification, hash checking, or expiry/validity checks.

## User-facing behavior

Explain the observed failure class without presenting a temporary gateway failure as a deleted repository. Show the last successful metadata timestamp and affected source/channel/architecture when known. Keep package discovery useful in offline/degraded mode, but clearly mark cached data and disable actions requiring fresh repository state.

Preserve Discover, PackageKit, Flatpak, and Snap boundaries. KPort health reporting is advisory/read-only and must not silently enable privileged package transactions.

## Security and non-goals

This contract does not authorize APT source edits, key installation, APT refresh, maintainer-script execution, or package transactions. It does not create a new Neon mirror, claim upstream control, or promise availability. Repository health is evidence for decisions, not a substitute for package provenance or signature verification.

## Implementation sequence and acceptance criteria

1. Define typed endpoint and observation records, separating Git overlays, binary archives, and package artifacts.
2. Add offline fixtures for 502/503/504, timeout, 404, missing Release, stale metadata, size/hash mismatch, invalid signature, and architecture-specific absence.
3. Implement bounded read-only probes and retry/circuit-breaker behavior; test deterministically without live APT changes.
4. Bind observations to source identity, suite, component, architecture, metadata digest, and observation time.
5. Expose stale/degraded states in package discovery without presenting cached availability as current.
6. Permit fallback only against an explicit trust-equivalent source; otherwise fail closed.
7. Keep install/upgrade, source activation, key changes, and privileged transactions behind their existing separate authorization and user-consent gates.

**Current implementation status:** this document records the intended contract only. No live endpoint probe, mirror switch, APT operation, package transaction, or production health monitor was run or enabled by this change.
