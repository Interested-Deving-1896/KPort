# Agnostic Filesystem Composition Engine

## Purpose

Define a backend-neutral contract for composing immutable package roots and general filesystem paths into a controlled view. This is a federation contract, not a new package manager, filesystem implementation, or privileged mount daemon.

Canonical contract schema: [filesystem-composition-contract.schema.json](../../schemas/agnostic-filesystem-composition/v1/filesystem-composition-contract.schema.json). The schema is authored and versioned here; consumers must pin an immutable KPort revision and verify the schema digest before use. The schema's KPort canonical revision for this proposal is `bc09a67e488aec23c6a61cb90d89803632501bc7`.

## Backend responsibilities

### pkgfs — immutable package-root union

The pinned fork is a read-only FUSE union for sets of read-only directories. Entries are merged and duplicate files resolve by first-in-list precedence. Its original stated use case is mounting read-only package roots together and creating a chroot from the resulting view.

- Fork: https://github.com/Interested-Deving-1896/pkgfs
- Upstream: https://github.com/andrewchambers/pkgfs
- Pinned fork commit: `60835cf20307681c6d7bbb3047b27017ac776f2d`
- License: GPL-2.0
- Commit signature: unsigned
- Source snapshot: last fork commit dated 2020-12-11; treat as legacy/unmaintained until independently reviewed.
- FUSE interface in source: FUSE 3 API.

Use only for immutable, digest-addressed package roots. The package manager remains authoritative for dependency resolution, package metadata and lifecycle. pkgfs does not replace the package database or package transaction engine.

### mergerfs — policy-driven path union

The pinned fork is based on trapexit/mergerfs. It combines filesystem paths into one view and supports configurable branch selection and creation policies. It is not a read-write overlay equivalent to OverlayFS; it does not provide whiteouts, RAID parity, redundancy or file splitting.

- Fork: https://github.com/Interested-Deving-1896/mergerfs
- Upstream: https://github.com/trapexit/mergerfs
- Pinned fork commit: `b302cc7d5e818a1918b1394be9b2561b678cc38e`
- License evidence: ISC in the repository LICENSE file and Debian copyright metadata; GitHub's license classifier reports NOASSERTION, so a separate license audit remains required.
- Commit signature: unsigned
- Source includes a heavily modified libfuse 2.x implementation and vendored dependencies; inventory and license review are required.

Use for controlled composition of storage/build paths, not as a substitute for immutable package-root semantics. A writable branch policy must be explicit, constrained to a disposable guest, and tested against the exact pinned source.

## Ownership across the federation

- **KPort** owns package metadata, dependency resolution, package lifecycle, immutable package-root export, and the package-facing composition request.
- **BDFS** owns isolated filesystem environments, FUSE/kernel capability qualification, mount namespace lifecycle, filesystem behavior tests, staged artifact layout, and cleanup evidence.
- **FSA** owns source discovery/pinning, license and provenance records, schema pinning, orchestration, idempotency, authorization gates, and promotion/synchronization policy.

No repository may independently redefine the shared contract or silently substitute one backend for the other.

## Safety and execution gates

The v1 contract is deliberately plan-only. It requires `execution_state=plan-only`, `mount_authorized=false`, and `host_identity_verified=false`. It does not authorize a mount, install, write, host mutation, or workflow dispatch.

Before execution can be enabled, a separately verified disposable Incus VM and host broker must establish: guest-kernel isolation; no host device, filesystem, runtime-socket, credential or signing-key passthrough; non-root build identity; resource limits; deny-by-default egress; immutable source and toolchain inputs; isolated mount namespaces; bounded mount lifetime; output quarantine; and cleanup evidence.

The host broker must authenticate its identity and sign evidence binding source commit, schema digest, policy digest, guest image, kernel/FUSE capabilities, mount options, input digests, output inventory, and cleanup result. Caller-provided booleans are not host evidence.

## Compatibility and qualification

A backend is eligible only when its source revision, license, required FUSE ABI, target kernel, architecture, mount options and policy are explicitly qualified. Missing or stale evidence fails closed. Read-only contract tests do not establish that FUSE mounts work or that the implementation is secure.

Required tests include duplicate-name precedence, directory merging, symlink and hardlink behavior, permissions, xattrs/ACLs where supported, failure of one branch, concurrent readers, attempted writes on pkgfs, mergerfs creation-policy behavior, mount/unmount cleanup, and resource-limit enforcement. Run these only in a disposable VM.

## Current status

This proposal records immutable source pins and a machine-readable plan contract. No upstream code has been built, executed, mounted, imported into a production image, or independently security-reviewed. No package has been installed or published.
