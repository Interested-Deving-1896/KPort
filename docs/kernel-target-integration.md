# KPort Linux Kernel Target Integration

Status: architecture contract and implementation plan. This document does not claim kernel build, module, boot or hardware support.

## Purpose

KPort participates in the Liqxanmod / Liquorix / XanMod and BDFS stack as the target-platform, hardware-capability, toolchain-metadata and kernel-adjacent package qualification layer. It does not replace LKF, LKM, BDFS or FSA.

## Component ownership

| Component | Owns | Must not become |
|---|---|---|
| Liqxanmod | Primary unified kernel product, pinned upstream source policy, patches and product configuration | Package manager or RootFS composer |
| Liquorix / XanMod | Independently pinned fallback source/product lanes and their own evidence | Implicitly trusted fallbacks |
| LKF | Kernel configuration, Kbuild invocation, kernel and module build execution | Hardware capability authority or package manager |
| LKM | Kernel inventory, selection and lifecycle state | Kernel compiler or source-of-truth for build-host capabilities |
| KPort | Target profiles, hardware evidence, target triples/sysroots/toolchain metadata, userspace flags and kernel-adjacent package qualification | Second Kbuild executor or global registry |
| BDFS | BTRFS/DwarFS RootFS composition, artifact manifests, verified kernel/module/package staging and image delivery | Kernel source/build manager |
| FSA | Cross-repository orchestration, authorization, shared contracts and provenance linking | Replacement for project-local domain policy |

## Data flow

1. A versioned target profile identifies the intended machine and OS: architecture, ABI, endianness, word size, CPU baseline, libc, distribution/release, initramfs implementation, package ecosystem and relevant hardware capabilities.
2. KPort validates the target profile and emits a deterministic plan-only JSON record. A typed KPort-to-LKF external-module request schema defines the future handoff shape, but the current planner does not yet produce or dispatch a runnable request.
3. LKF's KPort-facing strict module mode is implemented in [LKF PR #13](https://github.com/Interested-Deving-1896/lkf/pull/13): `--require-explicit` rejects implicit host KDIR/ARCH/compiler/source defaults and forbids installation. It remains an external-module Kbuild interface; the current KPort planner does not dispatch it.
4. LKF emits kernel/module artifacts and build metadata. The manifest records source commit, patch/config/toolchain digests, kernel release, architecture, ABI, headers and Module.symvers identity, artifact hashes, module vermagic, signing state and build provenance.
5. KPort qualifies target-specific kernel-adjacent packages (for example firmware, graphics/compute userspace, headers and initramfs dependencies) against the exact kernel and distribution tuple. Package build success is not driver or runtime proof.
6. BDFS verifies the manifests and stages compatible artifacts into a disposable BDFS RootFS or image workspace. BTRFS writable staging/snapshots and DwarFS archival/lower layers retain immutable artifact identity and provenance.
7. LKM consumes verified kernel inventory and lifecycle evidence. Liqxanmod is the primary lane; Liquorix and XanMod are fallback lanes only when each has independent, current build and compatibility evidence.
8. FSA links evidence across repositories and applies authorization/promotion policy. No project may silently overwrite another project's authoritative facts.

## Critical separation: build host vs target

KPort's existing C/C++/Rust/CMake flags are userspace build hints. They are not Linux kernel Kbuild configuration.

- Never pass host-detected CPU features or `-march=native` / `-mtune=native` into portable kernel builds.
- Never infer target hardware support from the runner that happens to execute CI.
- Distinguish kernel `ARCH`/`SRCARCH` from Debian package architecture aliases and Rust target triples.
- Distinguish native build, cross-build, cross-compile and package re-targeting; they are not synonyms.
- A kernel configuration option is selectable only when the selected kernel source, architecture and target profile support it.
- Use explicit kernel source and output directories. Do not let a build silently fall back to the running host's `/lib/modules/$(uname -r)/build` tree.
- KPort may recommend or validate a toolchain/sysroot tuple; LKF owns Kbuild invocation and validates the actual compiler and kernel build tree.

## Versioned target profile

A kernel target profile should include at least:

- `schema_version` and stable profile identifier;
- `build_host` and `target` as separate records;
- kernel architecture, userspace package architecture, target triple, ABI, endianness, word size and baseline CPU features;
- target OS/distribution/release, libc/runtime ABI, sysroot and initramfs implementation;
- compiler, linker, binutils/LLVM versions and immutable toolchain/sysroot digests;
- selected kernel product/lane, source repository and immutable commit, patch-set digest and configuration digest;
- explicit kernel source tree, Kbuild output tree, headers and `Module.symvers` identity;
- optional CPU/GPU/NPU capabilities with evidence source, observation time, confidence and qualification state;
- required firmware, driver and userspace package constraints;
- evidence states, test method, provenance references and known limitations.

Profiles must distinguish `unknown`, `observed`, `detected`, `build-target-supported`, `cross-build-validated`, `native-runtime-tested`, `driver-validated` and `verified-supported`. Missing evidence remains unknown; it is not a positive capability.

## Kernel and package artifact relationship

Kernel images, external modules, headers, firmware, initramfs dependencies and userspace accelerator runtimes are separate artifact classes. Their manifests must be linked, not flattened into a single generic package record.

At minimum, the build manifest should preserve:

- exact source commit and patch-set identity;
- kernel product/lane and release string;
- architecture, ABI and target tuple;
- configuration and toolchain digests;
- kernel build output identity, headers and `Module.symvers` digest where applicable;
- module vermagic and signature status;
- artifact hashes and SBOM/provenance references;
- package dependency closure and distribution qualification;
- test evidence and explicit unsupported/unknown states.

An unbuilt, stale, ABI-incompatible, unsigned-when-signature-required, tampered or otherwise unverified fallback is unavailable. It must never be counted as a successful fallback.

## RootFS and boot safety

BDFS stages only verified artifacts into disposable RootFS/image workspaces. Target-kernel initramfs generation must use the target kernel release and module tree, never assume `uname -r` identifies the kernel being packaged.

CI and ordinary pull-request workflows must not install a kernel on the runner, replace host initramfs, edit bootloader configuration, write EFI/NVRAM, reboot, or mutate a live RootFS/BTRFS topology. Preserve a known-good distribution recovery kernel and recovery entry in any future boot promotion workflow.

## Delivery milestones

1. **Contract — implemented in this branch:** versioned profile schema, four planning-only architecture fixtures, positive/negative contract tests and focused CI.
2. **Plan — implemented in this branch:** deterministic offline `kport kernel-plan PROFILE.json` command; emits a plan-only record and never builds, dispatches or mutates the host.
3. **Handoff contract — schema defined:** typed KPort-to-LKF external-module request schema requires explicit target/KDIR/source/toolchain/provenance fields and `install: false`; request production, LKF parsing and mock round-trip tests remain outstanding.
4. **Build proof:** LKF fixture proves explicit target architecture, toolchain and source/output paths are used.
5. **Package proof:** KPort validates kernel-adjacent package metadata and exact kernel/ABI compatibility.
6. **BDFS proof:** manifest verification and disposable RootFS staging, including mismatch and tamper rejection.
7. **End-to-end fixture:** pinned target profile -> KPort plan -> LKF fixture/build -> manifest verification -> KPort package qualification -> BDFS staging -> evidence report.
8. **Real build lanes:** only after the fixture is stable; non-publishing CI builds for explicitly supported architectures, with VM/device evidence kept distinct.

## Related work

- KPort issue #70 — kernel target integration tracking.
- KPort #48 — KDE Neon-first multi-target package and KDE Gear pipelines.
- KPort #57 — provider-neutral Source-to-BDFS integration.
- KPort #60 — target qualification registry.
- KPort #63 / PR #64 — shared FSA–BDFS–KPort architecture and hardware contract.
- BDFS #156 / PR #157 — BDFS kernel stack architecture.
- BDFS #208 — target-kernel-aware initramfs module staging.
- FSA #966, #968 and #1192 — capability discovery and shared architecture/hardware contracts.

## Scope

This document defines boundaries and staged acceptance criteria. It does not claim that KPort currently builds Linux kernels, that every listed architecture is supported, or that any kernel is bootable. Live installation, bootloader/EFI mutation, signing, publication, mirror propagation and protected hardware tests require their own explicit gates.