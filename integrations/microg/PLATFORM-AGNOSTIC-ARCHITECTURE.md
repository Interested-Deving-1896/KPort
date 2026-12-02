# Platform-agnostic MicroG capability in KPort

## Goal

KPort must treat MicroG as a cross-platform capability integrated with the KPort stack, not as an Android APK-only feature. A Git project or source repository may enter through package-source ingestion, dependency resolution, build/compile/package workflows, integrations, or a release-engine handoff. The MicroG capability resolves against the actual output target.

The target architecture is **runtime-agnostic MicroG core + explicit platform adapters**, not simply hosting Android MicroG in more Android runtimes:

- GmsCore separates reusable service/domain logic and neutral API contracts from Android framework bindings.
- OS service ports abstract identity, permissions, storage, location, networking, cryptography, scheduling and lifecycle.
- Platform adapters implement those ports for Android and, when genuinely implemented, native host operating systems.
- Android compatibility facades continue to expose Android framework/Play Services APIs for Android applications.

A native host can use a MicroG capability without a complete Android runtime when that capability has a neutral implementation and a qualified native adapter. Android applications that call Android framework APIs still require an Android-compatible API environment. A container/VM is an optional compatibility route, not a universal MicroG dependency.

This is a migration target, not a claim that the current Android GmsCore source has already been refactored. The [GmsCore runtime-agnostic architecture proposal](https://github.com/Interested-Deving-1896/GmsCore/pull/1) defines the first migration contract and is documentation-only.

## Scope: KPort entry points

The capability resolver is intended to be callable from:

- Git/source repository admission and source pinning;
- package and dependency metadata resolution;
- KPort integration and compatibility-layer selection;
- OS, distribution, image, container, VM and userspace build/compile/package workflows;
- package-set composition and repository publication;
- release-engine planning, artifact staging and release promotion;
- downstream consumers that request a MicroG capability profile.

The same request/result contract applies regardless of entry point. The request records source repository and immutable revision, entry point, intended target matrix, requested MicroG components/capabilities, packaging formats and policy constraints. The result is target-specific and evidence-bearing.

A repository being mirrored, indexed, synchronized, or present in KPort is **not** by itself authorization to execute its source, build it, publish it, or install MicroG. The release engine must pass an explicitly admitted source revision and authorized target matrix. Discovery and capability planning must not execute untrusted repository code.

## Capability resolution

KPort resolves MicroG compatibility per target and per component, not by OS name alone. Relevant inputs include:

- target OS/distribution/release, architecture and image/container/VM/device form;
- requested MicroG capability/component and versioned neutral API contract;
- selected platform adapter, host service facilities and adapter qualification;
- Android API level/runtime identity only when Android compatibility APIs or Android apps are requested;
- permissions, IPC and service lifecycle hooks;
- available package formats and target package manager/delivery adapter;
- source commit, build recipe/toolchain, licenses, provenance, signatures and policy evidence.

The resolver returns exactly one target status:

| Status | Meaning | KPort behavior |
|---|---|---|
| `supported` | Required capability and adapter are implemented and independently accepted for this exact target | May proceed through gated build, verification and target-native packaging |
| `partial` | Only a declared subset of components/capabilities/APIs is qualified | Only publish that subset and its limitations |
| `adapter-required` | A plausible host exists, but a required native or Android compatibility adapter is missing or not qualified | Stop MicroG build/publication; emit the missing adapter contract |
| `unsupported` | No compatible implementation exists for the requested capability | Continue the normal OS/project release without MicroG |
| `blocked` | Provenance, license, signature, security or authorization gate failed | Fail closed; do not promote MicroG artifacts |

A target may use APK, Debian packages, RPM, Pacstall packages, OCI layers, image overlays or another format only when a target-specific adapter and artifact contract exist. APK is Android-specific, not the universal MicroG format. KPort must not relabel an APK as a native package for another OS.

## Stack ownership and execution flow

1. **FSA/source admission** supplies repository identity, immutable commit/tag, authorization, release intent, target matrix and source evidence. KPort must not infer authorization from repository presence.
2. **KPort admission and resolver** validate the request, resolve target capabilities, select compatible MicroG components/adapters and produce a deterministic target-by-target plan.
3. **BDFS** owns OS/environment/userspace composition where the target is built through BDFS, including target capability discovery, source/build provenance, artifact verification and Btrfs/DwarFS blended-namespace semantics. KPort consumes published BDFS contracts; it must not guess BDFS engine APIs or mutate BDFS namespaces.
4. **GmsCore** supplies the reusable capability implementation/contracts and selected platform adapter. Android compatibility requests use the Android adapter; native requests use only a native adapter that actually implements the requested capability.
5. **Verification** checks source revision, license, build recipe/toolchain, artifact digest, signer identity and target compatibility. Only verified artifacts may be staged for publication.
6. **KPort package/release engines** validate target-native metadata and deliver artifacts using the target's documented package/repository/image adapter. Release promotion remains gated by evidence and authorization.
7. **OS adapter** owns activation, permissions, IPC/service lifecycle and acceptance tests. Android runtime activation is needed only for Android-specific compatibility surfaces. FSA correlates evidence and reports final release status.

KPort owns package metadata, dependency/selection policy, target-native publication and delivery. BDFS owns target/environment/userspace composition and blended namespace. FSA owns repository admission, authorization, orchestration and cross-repository evidence. GmsCore owns MicroG implementation and platform adapters. No duplicate package manager, environment manager, namespace manager or release orchestrator is introduced.

## MicroG source and platform boundaries

MicroG upstream remains authoritative for MicroG source. KPort can add build recipes, compatibility adapters, package metadata and integration contracts, but those do not by themselves make the upstream Android framework implementation portable. Genuine non-Android execution requires upstream architectural work: isolate reusable service logic from Android framework bindings, define stable platform interfaces, and implement/qualify adapters for each host. Such changes must be contributed to or maintained against the appropriate upstream source with pinned revisions and explicit maintenance ownership; KPort must not claim packaging alone has ported MicroG.

Where a target cannot host the Android APIs and no separately qualified native implementation exists, the correct result is `unsupported` or `adapter-required`, not a stub advertised as working MicroG.

## Security and release gates

- Pin repository sources to immutable commits; verify provenance, licenses and source integrity.
- Never execute untrusted source during discovery or capability planning.
- Require explicit source admission, target authorization and release policy.
- Do not infer support from OS names, package formats, repository presence or successful compilation alone.
- Require component/API compatibility tests and target-specific acceptance evidence.
- Fail closed on missing interfaces, invalid signatures, provenance gaps or policy failures.
- No implicit root, bootloader, signing-key, keystore, TEE or device access.
- No SafetyNet, Play Integrity or hardware-attestation bypass. The legacy `safetynet-fix` repository is excluded from MicroG components, builds, package sets and delivery.
- Keep planning separate from build, signing, publication, namespace promotion and device activation; each stage requires its own authorized adapter and evidence.

## Current implementation boundary

The existing `integrations/microg/package-set.schema.json` and APK validator remain the Android-specific package-set adapter. They are not the global capability contract. The platform-neutral request/result schemas define the KPort handoff and target status model; they do not assert every target currently has an executable MicroG adapter.

The BDFS MicroG work provides target/environment/userspace and blended-namespace planning. The KPort Android package-set work validates a contract but has not built, signed, published or installed APKs. GmsCore neutral-module extraction, non-Android adapters, real target builds, target-native package publication, runtime activation and acceptance tests remain implementation milestones. Do not mark a target `supported` until those gates pass.


## Build-system, compiler and language independence

The MicroG capability request/result contract is intentionally independent of any one build system or compiler. Extend that principle to implementation and artifact qualification:

- Record source language/standard, compiler family/version/target, build frontend/version, dependency lock/provenance, build-host requirements, runtime/ABI and artifact format for every component.
- Keep build-time tooling separate from runtime dependencies. Gradle/Android Gradle Plugin may build the Android adapter, but must not be imposed on native Linux/BDFS or other target adapters.
- Require reproducible, pinned inputs and shared contract tests across independent build frontends and conforming compilers where supported by the implementation language.
- Define cross-language APIs in versioned language-neutral schemas/protocols; generated bindings are derived outputs and must be tested against shared conformance vectors.
- Do not call a component compiler-agnostic merely because one compiler succeeds, or build-system-agnostic because one frontend can shell out to another tool.
- Keep runtime, compiler, build-system, target ABI and packaging format as distinct compatibility dimensions in qualification evidence.

The first GmsCore extraction may use a plain-JVM module to prove Android dependency isolation, but that is an intermediate step only: a JVM-only module is still runtime-dependent. Long-term native capabilities must be independently implementable and buildable for non-JVM targets without requiring Android Gradle Plugin, Android SDK or Gradle at runtime. No component becomes supported until its actual compiler/build/runtime/adapter matrix and acceptance evidence pass.
