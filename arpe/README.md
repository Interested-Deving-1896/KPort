# KPort ARPE — Agnostic Release Pipeline Engine

ARPE is KPort's provider-neutral release orchestration path:

`Git Source → KPort admission/package-target policy → Rust ARPE processing → BDFS blended namespace`

It is an additive engine. It does not replace Pacstall, KDE Neon source discovery, target-specific package backends, or KPort's existing package definitions.

## Current implementation boundary

The v1 slice now includes a versioned KPort admission contract, a literal-only Pacscript metadata generator, Rust admission validation, and an `import-admitted` path that binds the exact package/category/slot Pacscript digest and selected target to a full immutable Git revision. The existing Rust source importer checks out that revision, inventories and SHA-256 hashes regular files, creates a versioned `arpe-release.json` integrity/provenance manifest, and stages the snapshot below an already-mounted namespace. BDFS-owned build/artifact handoff and disposable executor integration are not yet wired.

The BDFS destination is a filesystem namespace, not a package registry API. ARPE writes through the mounted namespace as an ordinary filesystem client. It does **not** mount BDFS, load kernel modules, run privileged commands, publish to external package repositories, sign artifacts, or claim target-specific packages are buildable. Those remain separate, capability-gated integrations.

## Build

Requirements: Rust/Cargo (stable) and Git.

```sh
cd arpe
cargo fmt --check
cargo test
cargo clippy --all-targets -- -D warnings
cargo build --release
```

## Import a source release

The namespace root must already exist and must be the mounted, writable BDFS blend selected by the operator. ARPE checks that the directory exists, but does not independently prove its mount type or mount state. Credentials should be supplied through the normal Git credential helper or SSH agent; never put tokens in source URLs.

```sh
arpe import \
  --source https://github.com/KDE/karchive.git \
  --revision <tag-or-commit> \
  --package kf6-karchive \
  --namespace-root /mnt/bdfs-blend
```

The default destination is `packages/<package>/<resolved-commit>`, so multiple immutable revisions can coexist. Supply `--namespace-path` to select another clean relative path below the namespace root. Existing destinations are never overwritten.

## Generate a KPort admission record

The offline generator reads only literal scalar assignments; it never sources
or evaluates a Pacscript. It ignores `url` and `source[]`, requiring the
explicit `KPORT_ARPE_GIT_URL` and `KPORT_ARPE_GIT_REVISION` fields described
in `packages/PACSCRIPT_FORMAT.md`. Target, backend, policy and evidence inputs
must be supplied explicitly. The default decision is `needs_review`; choose
`--decision admitted` only after the relevant policy/review process has
actually admitted that exact package and target.

```sh
python3 arpe/scripts/generate-kport-admission.py \
  --repo-root . \
  --pacscript packages/[category]/[pkgname]/[pkgname].pacscript \
  --architecture x86_64 --target-triple x86_64-linux-gnu --abi gnu \
  --qualification declared --backend-version [pacstall-version] \
  --policy-revision [policy-revision] --decision admitted \
  --evidence [evidence-reference] \
  --output /tmp/package-admission.json
python3 arpe/scripts/validate-kport-admission.py /tmp/package-admission.json
```

The output file is created exclusively (never overwritten). A `needs_review`
or `rejected` record is intentionally refused by the Rust `arpe admit`
command. Generating a record does not authorize execution or a build.


## Import only an admitted package source

`arpe import-admitted` is the guarded bridge from KPort's reviewed admission
record to source intake. It requires an admitted v1 record, verifies the exact
Pacscript SHA-256 and package/category/slot path in the supplied KPort checkout,
validates architecture-specific CPU/GPU tier and target-triple consistency,
and requires the caller's architecture, target triple and ABI to match the
record exactly. It then fetches the full immutable Git object ID and refuses
if the resolved commit differs. Non-null source subdirectories are unsupported
in v1 and fail closed.

```sh
arpe import-admitted \
  --manifest /path/to/admission.json \
  --repo-root /path/to/KPort \
  --architecture x86_64 --target-triple x86_64-linux-gnu --abi gnu \
  --namespace-root /mnt/bdfs-blend
```

The namespace root must already exist and be the operator-selected writable
BDFS blend. This command stages source only; it does not execute a Pacscript,
build a package, independently prove the mount type, sign, publish, install or
deploy an artifact.

## Verify an exported release

```sh
arpe verify --release-dir /mnt/bdfs-blend/packages/kf6-karchive
```

Verification recomputes every regular-file hash and rejects missing, changed, or additional files.

## Safety and semantics

- GitHub, GitLab, and other Git servers are accessed through Git itself; ARPE does not assume a provider-specific API.
- HTTPS, SSH URL form (`ssh://`), and local `file://` sources are accepted. URL-embedded credentials are rejected.
- The requested ref is detached at an exact commit; the resolved commit ID is recorded.
- Symlinks, special filesystem entries, Git submodules, and unresolved Git LFS pointers are rejected in this initial export profile rather than silently omitted or dereferenced.
- Package identifiers and namespace-relative paths are validated; path traversal and overwriting an existing release are refused.
- A failed import never promotes a partial staging tree.
- The manifest records source, requested revision, resolved commit, namespace path, and file hashes. It is an integrity/provenance record, not a signed attestation or SBOM.

## Roadmap / extension points

1. Add provider capability adapters without changing the Git-source contract.
2. Add package-backend adapters (Pacstall, Debian, APK/cports, FreeBSD ports, Craft, Android, Windows/ReactOS) behind explicit target capabilities.
3. Add package metadata, license and SBOM collection, build/toolchain provenance, signatures and attestations.
4. Add a BDFS capability handshake and optional BDFS CLI/daemon adapter. Keep filesystem staging as the portable baseline.
5. Add promotion policies and publication adapters only in protected trusted release workflows.

Unsupported operations must return an explicit unsupported result; source import must never be mistaken for a successful target build or package publication.
