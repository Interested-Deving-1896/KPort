# xnulinux build and packaging integration

## Role

KPort is the portable build-recipe and distribution layer for xnulinux-adjacent artifacts. It consumes the BDFS platform capability contract and qualification evidence; it does not determine kernel/hardware support independently.

The authoritative capability schema is maintained by BDFS:
[`btrfs-dwarfs-framework/schemas/xnulinux-platform-capability.schema.json`](https://github.com/Interested-Deving-1896/btrfs-dwarfs-framework/blob/main/schemas/xnulinux-platform-capability.schema.json).

## Package boundaries

KPort may describe and package, where technically and legally appropriate:

- Build tooling and reproducible source-build recipes.
- FKI and xnulinux build outputs for explicitly qualified Linux host profiles, subject to each component's license and kernel ABI.
- Host-side helper utilities, service-unit templates, diagnostics and profile validators.
- GPU bridge components only for the matching qualified host/DRM/Vulkan profile.
- Debug symbols, manifests, SBOM/provenance and test evidence.

KPort must not package or redistribute Apple proprietary binaries, macOS system disks, trust caches, operator credentials, or user-provided installation media. Preserve the separate upstream licenses; do not apply one package-level license to mixed-license components without review.

## Build target model

Build targets must be keyed by the complete platform profile, not by architecture alone. At minimum record:

- Host architecture and ABI.
- Linux kernel release/ABI and matching headers.
- Required CPU features and page size.
- Toolchain and source revisions.
- Device adapter selection (storage/network/display/DRM/GPU).
- BDFS profile identifier and qualification state.
- Artifact format, digest, license metadata and provenance.

A package built for one Linux kernel ABI or GPU stack must not be advertised as generally portable to all machines of that CPU architecture.

## Qualification policy

- Candidate profiles may run metadata/schema validation and unprivileged compile checks.
- Buildable profiles may publish build artifacts after reproducible-build and license checks.
- Boot-tested/runtime-qualified profiles may be advertised only when the exact hardware/kernel profile has matching test evidence.
- Hardware detection alone is never sufficient to publish a support claim.
- GPU acceleration and CPU rendering are distinct build/runtime capabilities.

## Distribution outputs

Keep artifact formats adapter-driven (for example, Debian packages, RPMs, Arch/Pacman packages, source archives, OCI build environments, and kernel-module bundles) and only enable formats that have a maintained recipe and validation path. Do not force one universal binary across incompatible kernel ABIs.

## FSA integration

FSA coordinates KPort recipe validation, dependency updates, CI dispatch and consumer reconciliation using the existing orchestration and integration mechanisms. Workflow dispatch success is not package-build success; the artifact digest, test result and profile revision must be read back and verified before promotion.

## Enforced profile gate

The repository now includes `scripts/xnulinux-profile-gate.py`. KPort build automation must call it with the BDFS-owned schema, the host profile, the exact xnulinux source commit, and the exact target Linux kernel release before compiling a profile-specific artifact:

```sh
python3 scripts/xnulinux-profile-gate.py \
  --schema /path/to/btrfs-dwarfs-framework/schemas/xnulinux-platform-capability.schema.json \
  --profile /path/to/xnulinux-host-profile.json \
  --source-revision "$XNULINUX_SOURCE_REVISION" \
  --kernel-release "$TARGET_KERNEL_RELEASE"
```

The gate rejects candidate-only profiles, stale source revisions, kernel ABI mismatches, missing required CPU features, unavailable kernel headers, and page-size mismatches. Passing this gate authorizes a build attempt only; it does not promote the profile to boot-tested or runtime-qualified. The `xnulinux-profile-gate.yml` workflow runs regression tests for the gate itself.

The canonical profile collector is maintained by BDFS at `scripts/bdfs-xnulinux-inventory.py`; the similarly named xnulinux helper is a local convenience preflight. KPort must consume the BDFS schema/profile and must not treat either inventory result as qualification evidence.

## Executable profile-gated source hand-off

The `.github/workflows/xnulinux-profile-gated-bundle.yml` workflow can be called by another workflow or started manually. It requires:

- The exact 40-character xnulinux source commit.
- The exact Linux kernel release represented by the profile.
- A complete BDFS profile JSON document in a build-qualified state.

The workflow checks out xnulinux at that immutable commit, validates the profile against the BDFS schema revision pinned in the workflow, and produces a deterministic, SHA-256-addressed source archive with an embedded provenance manifest. The archive is a source hand-off artifact, **not** a compiled KPort package or proof that XNU boots. Candidate profiles are deliberately rejected. A later integration must replace the pinned BDFS schema commit when the contract is intentionally versioned forward.

The source-bundle builder independently verifies that the checkout and profile refer to the same xnulinux commit. It does not execute build scripts, load modules, reserve memory, or alter the runner.

The current reference gate is ARM64-only (`aarch64`/`arm64`) and enforces at least 16 GiB of host RAM with at least 8 GiB declared for the XNU reservation. A passing candidate profile is still not sufficient: the BDFS qualification state must independently be `buildable`, `boot-tested`, or `runtime-qualified` for the gate to pass.

The current workflow pins the BDFS schema checkout to `db46aa2142a8a8d0fd42ac3237265f36ee64b56c`, the current capability-contract PR head. Move this pin only when a reviewed BDFS schema revision supersedes it.

The KPort reusable/manual workflow also runs the profile consumer shipped by the exact checked-out xnulinux source revision in `build` mode before KPort's own packaging gate. This makes both the source project and KPort independently reject candidate-only or mismatched profiles before producing the source hand-off artifact.
