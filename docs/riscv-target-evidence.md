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
| RV32 Linux | Not claimed by the current riscv64 toolchain path |
| RV32/RV64 bare metal | Not claimed by the Linux userspace package pipeline |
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

- [RISC-V Ratified Specifications Library](https://docs.riscv.org/) — ratified ISA and profile specifications.
- [RISC-V organization](https://github.com/riscv) — specification and ecosystem repositories; select the authoritative repository for each fact.
- [RVA23 profiles](https://docs.riscv.org/reference/rva23/v1.0/rva23-profiles.html) — application-processor profile requirements.
- [RISC-V profiles overview](https://github.com/riscv/riscv-profiles) — profile framework and distinction between ISA profiles and platforms.
- [LLVM RISC-V usage](https://llvm.org/docs/RISCVUsage.html) — compiler target and profile support information.

Upstream references are not a substitute for pinning the specification version, toolchain version and collected target evidence in a qualification record.

## Safety and ownership

KPort owns package-target, CPU/GPU/NPU detection and toolchain metadata. BDFS owns filesystem/image and kernel/driver lifecycle. FSA owns cross-project discovery and controlled orchestration. This contract adds no dispatcher, registry authority or live execution path.

Schema validation is offline and read-only. It does not install cross compilers, register dpkg architectures, build packages, modify kernels, write bootloaders, sign artifacts or publish packages.
