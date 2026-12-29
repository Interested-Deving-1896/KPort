# Shared Architecture & Hardware Capability Contract

**Contract version:** 1.0.0  
**Canonical schema owner:** KPort  
**Consumers:** Fork-Sync-All (FSA), Btrfs-Dwarfs-Framework (BDFS), and KPort

## Purpose

This contract is the versioned interchange format for architecture, hardware, toolchain, and qualification evidence shared by the three projects. It is an evidence format, not a support promise, scheduler, authorization mechanism, or deployment interface.

## Project ownership

| Project | Owns |
|---|---|
| KPort | CPU/GPU/NPU detection vocabulary, target triples, compiler/toolchain and package-target qualification |
| BDFS | OS/userspace, kernel/driver, firmware/boot, rootfs/image and system-level qualification |
| FSA | Cross-repository discovery, provenance tracking, compatibility orchestration and controlled propagation |

Each project remains authoritative for facts in its domain. A consumer must not rewrite another project's domain facts as if it owned them.

## Qualification states

- `observed`: raw evidence was collected.
- `detected`: a detector classified the observation.
- `build-target-supported`: the project declares a build target; no successful build is implied.
- `cross-build-validated`: a cross-build completed and was checked.
- `native-runtime-tested`: the artifact was run on native target hardware or a faithful target runtime.
- `driver-validated`: the required driver stack was tested.
- `verified-supported`: all stated project-specific acceptance evidence is present.
- `unsupported`: a test or explicit constraint establishes non-support.
- `unknown`: evidence is missing, stale, contradictory, or inconclusive.

A CPU/GPU/NPU vendor or model match, architecture label, compiler success, QEMU presence, or runtime availability alone must never be promoted to `verified-supported`.

## Evidence requirements

Every record identifies its source, collection timestamp, method, and confidence. Where available, include the source revision and test identifier. Preserve unknown values as null/unknown; do not silently substitute guessed values. Record constraints and coverage gaps.

## Integration rules

1. KPort publishes schema changes with semantic versioning and compatibility notes.
2. FSA discovers and propagates pinned schema revisions; it does not become the owner of KPort or BDFS product facts.
3. BDFS consumes the schema to qualify system images, kernels, firmware, and drivers.
4. KPort consumes the same schema for package, ABI, toolchain, and target qualification.
5. Consumers may add project-local extension documents, but must not mutate the shared schema or overload shared fields with project-specific semantics.
6. Schema validation and evidence collection are read-only unless a separately authorized build/test workflow is invoked.
7. Cross-compilation, emulation, and native execution are distinct evidence methods and must be recorded as such.

## Relationship to existing work

- FSA: [#1192](https://github.com/Interested-Deving-1896/fork-sync-all/issues/1192), [#968](https://github.com/Interested-Deving-1896/fork-sync-all/issues/968), [#966](https://github.com/Interested-Deving-1896/fork-sync-all/issues/966)
- BDFS: [#148](https://github.com/Interested-Deving-1896/btrfs-dwarfs-framework/issues/148)
- KPort: [#63](https://github.com/Interested-Deving-1896/KPort/issues/63), [#60](https://github.com/Interested-Deving-1896/KPort/issues/60)

## Initial limitations

The current hardware detector reports CPU/GPU/NPU tiers and feature flags. The existing cross-toolchain helper supports a limited Linux target set (i386, arm64, riscv64, amd64). This contract does not claim complete coverage of Framework devices, Android, BSD, firmware, kernel/driver combinations, or every distribution target. Those require separately collected evidence and project-specific tests.
