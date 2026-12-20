# ARPE — Agnostic Release Pipeline Engine

**Status:** Initial implementation in review; release staging is implemented, while package builds and publication remain separate capability-gated stages.

## Purpose

ARPE is KPort's orchestration engine for moving versioned upstream source through package/target policy into reproducible, verifiable release outputs. Its target route is:

```text
Git Source → KPort admission/package-target policy → Rust ARPE processing → BDFS blended namespace
```

The route describes four distinct responsibilities:

1. **Git Source** — provider-neutral source identity and an explicitly requested immutable or resolvable ref.
2. **KPort admission/package-target policy** — package identity, source admission, backend semantics, dependency/target selection and compatibility policy. KPort remains the package-domain authority; it does not replace BDFS build execution.
3. **Rust ARPE** — deterministic release processing, validation, source inventory, integrity metadata and typed handoff.
4. **BDFS blended namespace** — BDFS-owned artifact/build lifecycle and filesystem composition; the current v1 CLI uses an already-mounted blend as a simple filesystem staging destination only.

ARPE does not conflate source import with compilation, package generation, signing, publication, or OS image creation. The current v1 implementation does not yet execute a separate KPort admission adapter or invoke BDFS's canonical builder/artifact API; it directly acquires the caller-selected Git source in the Rust CLI and stages a source snapshot.

## Engine contract

Each stage reports one of: `supported`, `unsupported`, `not_configured`, `failed`, or `completed`. A downstream stage may run only after its required inputs and validations have completed.

| Stage | Initial contract | Explicit non-goals |
|---|---|---|
| Git source | Clone a provider-neutral Git URL; checkout a ref detached; record full commit | Provider-specific release API, automatic branch guessing |
| Rust processing | Validate inputs, inventory regular files, hash content, write schema-versioned manifest | Claiming compilation or target compatibility |
| BDFS export | Atomic staging below an already-mounted blend namespace; no overwrite | Mounting filesystems, kernel changes, privileged operations |
| Package build | Future adapter contract | Never inferred from source import |
| Publish/sign | Future protected adapter contract | No publishing/signing from untrusted pull requests |

## Release manifest v1

`arpe-release.json` contains:

- schema version and engine identity;
- package identifier;
- source URL without embedded credentials;
- requested Git revision and resolved full commit ID;
- destination namespace-relative path;
- sorted file inventory with byte sizes and SHA-256 hashes.

The manifest is an integrity and source-provenance record. It is not a signed attestation, SBOM, license conclusion, or proof that the source builds.

## BDFS integration boundary

BDFS currently provides a unified filesystem namespace over a writable BTRFS upper layer and one or more DwarFS-backed lower layers. ARPE therefore treats a mounted blend as a normal filesystem destination. It must not assume a package registry protocol or issue mount/kernel operations.

The first exporter:

- requires an existing namespace root; the operator is responsible for confirming it is the intended writable BDFS blend (ARPE does not independently identify the mount type);
- accepts only clean relative destination paths;
- rejects symlinks, special files, Git submodules and unresolved Git LFS pointers in the initial profile;
- stages to a temporary directory under the namespace root;
- promotes by same-filesystem rename;
- refuses to overwrite an existing release. By default, releases are stored at `packages/<package>/<resolved-commit>` so revisions coexist.

A later BDFS adapter may negotiate capabilities and call BDFS-specific operations, but the portable filesystem exporter remains available.

## Relationship to KPort backends and target work

ARPE is an orchestration layer, not a replacement package manager. It should reuse KPort's existing source definitions, package database, dependency graph, USE flags, hardware capability contract and backend-specific recipes. Existing Pacstall/KDE Neon generation and build flows remain authoritative for their targets.

Future adapters must keep native package semantics distinct (for example Pacstall vs APK/cports vs FreeBSD ports vs Craft/Android/Windows). A successful source import must never imply that a target is supported or that a package has been built.

## Security and release policy

- Do not embed credentials in source URLs or manifests.
- Use Git credential helpers, short-lived tokens, or SSH agents supplied by the execution environment.
- Pin release inputs to immutable commits for production promotion.
- Keep secrets and signing keys out of pull-request jobs.
- Require explicit target capability, successful build/test evidence, license/SBOM checks, and policy approval before publication.
- Preserve upstream license and attribution data; add automated license/SBOM collection before calling the release fully compliant.
- Do not mount or mutate BDFS devices from CI.

## Acceptance criteria for v1

- Rust CLI builds, formats, tests and passes Clippy in CI.
- A source import resolves a full commit and writes a deterministic file inventory.
- Export is atomic and cannot overwrite an existing release.
- Verification detects changed, missing and additional files.
- Invalid paths, embedded credentials, symlinks and unsupported filesystem entries fail closed.
- Existing KPort package generation and build workflows are unaffected.
