# RISC-V target evidence in KPort

KPort already has a limited RISC-V 64-bit Linux path. This document describes the evidence boundary; it does not claim universal RISC-V board or ISA-profile support.

## Existing KPort coverage

The current implementation includes:

- Linux host detection for `riscv64`, with unknown/incomplete ISA evidence kept explicitly unknown.
- Native RISC-V build-flag generation refuses to proceed when the detector cannot establish the RV64GC baseline.
- Coarse KPort CPU tiers `riscv64-rv64gc` and `riscv64-rv64gcv`.
- GNU Linux cross-toolchain metadata using `riscv64-linux-gnu`.
- Rust target metadata using `riscv64gc-unknown-linux-gnu`.
- C/C++ flags using `-march=rv64gc` or `-march=rv64gcv` with the `lp64d` ABI.
- Debian Ports riscv64 source metadata and KF6/Qt6/Plasma6 package mappings.

The detector grants the `rv64gc` tier only when the observed ISA string identifies RV64I plus the complete M/A/F/D/C extension set. The `rv64gcv` tier additionally requires the full single-letter V extension; a Zve subset does not imply the full V extension. Missing, malformed, wrong-XLEN or incomplete ISA evidence yields `riscv64-unknown`, and native RISC-V flag generation fails closed for that state. Versioned underscore extension tokens are accepted.

The read-only `kport-toolchain.sh check riscv64` path additionally compares the installed GNU compiler's `-dumpmachine` result with `riscv64-linux-gnu` and performs a non-linking syntax probe using `-march=rv64gc -mabi=lp64d`. This establishes only compiler target/flag acceptance; it does not prove a usable sysroot, libc/package ABI closure, link success, Rust code generation, runtime behavior or board support.

These facts represent declared implementation paths and package metadata. They do not prove that a particular board, GPU, NPU, driver, kernel, package set, or physical device is validated.

## RV32: upstream capability versus KPort package qualification

RV32 must not be collapsed into the current RV64 Linux package path. Upstream Linux retains a RISC-V `ARCH_RV32I` kernel configuration and selects the 32-bit kernel word size explicitly. This establishes an upstream kernel build configuration, not support for every RV32 SoC or a distribution-ready userspace. As of the Linux 6.13 discussion, upstream maintainers noted that no specific 32-bit SoC was supported in `arch/riscv/`, although the generic QEMU model could work; current kernel source and later RV32 development should be checked at the pinned revision used for each qualification.

The RISC-V GNU toolchain project documents Linux/glibc and Linux/musl toolchain builds for RV32, for example `--with-arch=rv32gc --with-abi=ilp32d`. A multilib toolchain can also contain both RV32 and RV64 variants. The compiler executable prefix may remain `riscv64-unknown-linux-gnu-` while the selected `-march` and `-mabi` generate RV32 code; therefore the compiler's command name or target triple alone is not sufficient evidence of the actual ABI.

QEMU system emulation supports both `qemu-system-riscv32` and `qemu-system-riscv64`. Emulation can qualify a declared guest/kernel configuration only when the exact machine, kernel, firmware, initramfs/rootfs, toolchain and test results are recorded; it is not native hardware qualification.

Debian's official Ports list currently identifies riscv64, not a riscv32 release architecture. Consequently, KPort must not infer an official Debian riscv32 package repository, package ABI closure or KDE Neon/Plasma package availability from generic GNU toolchain support.

| RV32 capability | Evidence position |
|---|---|
| Mainline Linux RV32 kernel configuration | Present upstream as `ARCH_RV32I`; LKFM/BDFS must own and qualify actual kernel builds and supported platforms |
| GNU Linux RV32 compiler | Upstream GNU toolchain documents RV32 Linux libc builds and `ilp32*` ABIs; exact compiler/sysroot/link test remains required |
| RV32 Linux userspace runtime | Not yet qualified by KPort; requires an identified libc, sysroot, ABI, loader and runtime environment |
| Debian/KDE Neon package ecosystem | No official Debian riscv32 release port is established by the current evidence; do not claim package availability |
| QEMU RV32 system emulation | Emulator target exists; guest boot/runtime qualification remains a separate recorded test |
| RV32 bare metal | Separate execution environment and toolchain/libc contract; not a Linux userspace target |

The safe next step is an explicit RV32 target record with independent kernel-build, userspace-build, package-availability, emulation and native-runtime statuses. KPort should consume the canonical architecture identifiers and qualification evidence produced by the architecture programme rather than inventing a second registry.

## ISA, profile and platform are separate

A RISC-V ISA string describes a base ISA and extensions. A ratified architecture profile is a separately defined collection of mandatory and optional requirements. A platform additionally defines execution environment, boot, firmware, device discovery, ABI and other system contracts.

Therefore:

- `rv64gc` is a KPort coarse CPU tier, not a synonym for RVA22 or RVA23 conformance.
- `rv64gcv` indicates a vector-capable tier in KPort's current vocabulary; it does not by itself establish RVA23 conformance or a specific vector length.
- Profile claims must name the exact ratified profile and specification version, and carry evidence. The shared architecture/hardware schema represents this in `subject.isa.profile_claim`.
- A board/vendor/model match is not proof of a working graphics, Vulkan, OpenCL, NPU or TPU stack.
- Cross-compilation, emulation, native runtime testing, driver validation and verified support remain distinct qualification states.

## Current support boundary

| Target family | Current KPort position |
|---|---|
| RV64 Linux userspace | Existing declared target path; qualification remains distribution/toolchain/package specific |
| Unknown/incomplete ISA | Explicit `riscv64-unknown`; native target flags are refused |
| RV64GC | Existing coarse tier and GNU/Rust target metadata |
| RV64GCV | Existing coarse tier and flag path; vector length and application compatibility require separate evidence |
| RVA22 / RVA23 / RVB23 | Profile claims require exact upstream specification and target evidence; never inferred from a KPort tier |
| RV32 Linux kernel | Upstream configuration exists; kernel build/boot qualification belongs to LKFM/BDFS and is not implied by KPort's userspace pipeline |
| RV32 Linux userspace/packages | Not yet qualified by KPort; GNU toolchain capability alone does not establish sysroot, distro, loader or package support |
| RV32/RV64 bare metal | Separate target environment; not claimed by the Linux userspace package pipeline |
| Specific boards and SoCs | Require board-specific firmware, kernel, driver, boot and runtime evidence |

## Shared evidence shape

The shared contract adds an optional architecture-specific `subject.isa` object for RISC-V:

- `family`: `riscv`
- `base`: `rv32i` or `rv64i`
- `xlen`: 32 or 64, constrained to agree with the base
- `extensions`: observed extension identifiers
- `profile_claim`: null unless a named profile is being evaluated; a verified claim requires an evidence reference and specification version

The field is additive to contract v1.0.0. Existing non-RISC-V records remain valid. Consumers must preserve unknown or unverified status rather than promoting a declaration into a support claim.

## Upstream authorities

- [Linux RISC-V Kconfig](https://github.com/torvalds/linux/blob/master/arch/riscv/Kconfig) — RV32I/RV64I kernel configuration choices; pin the exact commit for qualification.
- [RISC-V GNU toolchain](https://github.com/riscv-collab/riscv-gnu-toolchain) — Linux libc toolchain builds, RV32/RV64 ISA and ABI configuration, and multilib.
- [QEMU RISC-V system emulation](https://www.qemu.org/docs/master/system/target-riscv.html) — RV32 and RV64 system emulation.
- [Debian Ports](https://www.debian.org/ports/) — official distribution architecture status; distinguish official ports from experimental/downstream ports.
- [RISC-V Ratified Specifications Library](https://docs.riscv.org/) — ratified ISA and profile specifications.
- [RISC-V organization](https://github.com/riscv) — specification and ecosystem repositories; select the authoritative repository for each fact.
- [RVA23 profiles](https://docs.riscv.org/reference/rva23/v1.0/rva23-profiles.html) — application-processor profile requirements.
- [RISC-V profiles overview](https://github.com/riscv/riscv-profiles) — profile framework and distinction between ISA profiles and platforms.
- [LLVM RISC-V usage](https://llvm.org/docs/RISCVUsage.html) — compiler target and profile support information.

Upstream references are not a substitute for pinning the specification version, toolchain version and collected target evidence in a qualification record.

## Cross-project architecture programme

This RISC-V work is one slice of the historical/current mainline Linux architecture programme, not a standalone architecture inventory. The canonical architecture registry and kernel-target qualification orchestration belong to LKFM; BDFS owns reproducible filesystem, package-rootfs and image integration; KPort consumes the shared identifiers and reports package/build capability without maintaining a divergent architecture list.

- [BDFS architecture programme — issue #286](https://github.com/Interested-Deving-1896/btrfs-dwarfs-framework/issues/286)
- [LKFM architecture registry and qualification — issue #31](https://github.com/Interested-Deving-1896/Linux-Kernel-Framework-Manager/issues/31)

## Safety and ownership

KPort owns package-target, CPU/GPU/NPU detection and toolchain metadata. BDFS owns filesystem/image and kernel/driver lifecycle. LKFM owns kernel source, Kbuild configuration and kernel-target qualification orchestration. FSA owns cross-project discovery and controlled orchestration. This contract adds no dispatcher, registry authority or live execution path.

Schema validation is offline and read-only. It does not install cross compilers, register dpkg architectures, build packages, modify kernels, write bootloaders, sign artifacts or publish packages.
