# Platform-agnostic MicroG capability in KPort

## Goal

KPort must treat MicroG as a cross-platform capability integrated with the KPort stack, not as an Android APK-only feature. A Git project or source repository may enter through package-source ingestion, dependency resolution, build/compile/package workflows, integrations, or a release-engine handoff. The MicroG capability must be discoverable at each supported entry point and resolve against the actual output target.

This is a capability and integration goal, **not** a claim that Android MicroG binaries or Android framework services run natively on every operating system. MicroG implements Android framework/service APIs. A non-Android target is supported only if it provides a compatible Android runtime/container/VM/compatibility layer or a separately qualified implementation adapter exposing the required APIs and lifecycle. Otherwise KPort must report `adapter-required` or `unsupported`, preserve the ordinary target pipeline, and omit MicroG artifacts.

## Scope: KPort entry points

The capability resolver is intended to be callable from:

- Git/source repository admission and source pinning;
- package and dependency metadata resolution;
- KPort integration and compatibility-layer selection;
- OS, distribution, image, container, VM and userspace build/compile/package workflows;
- package-set composition and repository publication;
- release-engine planning, artifact staging and release promotion;
- downstream consumers that request a MicroG capability profile.

The same request/result contract applies regardless of the entry point. The request records the source repository and immutable revision, the entry point, intended target matrix, requested MicroG components/APIs, packaging formats and policy constraints. The result is target-specific and evidence-bearing.

A repository being mirrored, indexed, synchronized, or present in KPort is **not** by itself authorization to execute its source, build it, publish it, or install MicroG. The release engine must pass an explicitly admitted source revision and authorized target matrix. Discovery and capability planning must not execute untrusted repository code.

## Capability resolution

KPort resolves MicroG compatibility per target and per component, not by OS name alone. Relevant inputs include:

- target OS/distribution/release, architecture and image/container/VM/device form;
- Android API level and Android runtime/compatibility-layer identity, if present;
- required Android framework/service APIs, IPC, permissions and service lifecycle hooks;
- selected MicroG components and optional providers/backends;
- available package formats and target package manager/delivery adapter;
- source commit, build recipe/toolchain, licenses, provenance, signatures and policy evidence.

The resolver returns exactly one target status:

| Status | Meaning | KPort behavior |
|---|---|---|
| `supported` | Required APIs and lifecycle are provided by a tested runtime or qualified adapter | May proceed through gated build, verification and target-native packaging |
| `partial` | Only a declared subset of components/APIs is qualified | Only publish that subset and its limitations |
| `adapter-required` | A plausible host exists, but no maintained/qualified adapter is registered | Stop MicroG build/publication; emit the missing adapter contract |
| `unsupported` | No compatible API host or implementation exists | Continue the normal OS/project release without MicroG |
| `blocked` | Provenance, license, signature, security or authorization gate failed | Fail closed; do not promote MicroG artifacts |

A target may use APK, Debian packages, RPM, Pacstall packages, OCI layers, image overlays or another format only when a target-specific adapter and artifact contract exist. APK is an Android-specific adapter, not the universal MicroG format. KPort must not relabel an APK as a native package for another OS.

## Stack ownership and execution flow

1. **FSA/source admission** supplies repository identity, immutable commit/tag, authorization, release intent, target matrix and source evidence. KPort must not infer authorization from repository presence.
2. **KPort admission and resolver** validate the request, resolve target capabilities, select compatible MicroG components/adapters and produce a deterministic target-by-target plan.
3. **BDFS** owns OS/environment/userspace composition where the target is built through BDFS, including target capability discovery, source/build provenance, artifact verification and Btrfs/DwarFS blended-namespace semantics. KPort consumes published BDFS contracts; it must not guess BDFS engine APIs or mutate BDFS namespaces.
4. **MicroG build adapters** build or obtain only the pinned upstream components and target-specific integration artifacts through documented, reproducible interfaces. Android GmsCore/UnifiedNlp APKs remain Android adapter outputs.
5. **Verification** checks source revision, license, build recipe/toolchain, artifact digest, signer identity and target compatibility. Only verified artifacts may be staged for publication.
6. **KPort package/release engines** validate target-native metadata and deliver artifacts using the target's documented package/repository/image adapter. Release promotion remains gated by evidence and authorization.
7. **OS/runtime adapter** owns activation, permissions, IPC/service lifecycle and acceptance tests. FSA correlates the evidence and reports final release status.

KPort owns package metadata, dependency/selection policy, target-native publication and delivery. BDFS owns target/environment/userspace composition and blended namespace. FSA owns repository admission, authorization, orchestration and cross-repository evidence. Downstream OS/ROM/runtime adapters own activation and acceptance. No duplicate package manager, environment manager, namespace manager or release orchestrator is introduced.

## MicroG source and platform boundaries

MicroG upstream remains authoritative for MicroG source. KPort can add build recipes, compatibility adapters, package metadata and integration contracts, but those do not by themselves make the upstream Android framework implementation portable. Genuine non-Android execution may require upstream architectural work in MicroG itself: isolate reusable service logic from Android framework bindings, define stable platform interfaces, and implement/qualify adapters for each host runtime. Such changes must be contributed to or maintained against the appropriate upstream source with pinned revisions and explicit maintenance ownership; KPort must not claim that packaging alone has ported MicroG.

Where a target cannot host the Android APIs and no separately qualified implementation exists, the correct result is `unsupported`, not a stub advertised as working MicroG.

## Security and release gates

- Pin repository sources to immutable commits; verify provenance, licenses and source integrity.
- Never execute untrusted source during discovery or capability planning.
- Require explicit source admission, target authorization and release policy.
- Do not infer support from OS names, package formats, repository presence or successful compilation alone.
- Require component/API compatibility tests and target-specific runtime acceptance evidence.
- Fail closed on missing interfaces, invalid signatures, provenance gaps or policy failures.
- No implicit root, bootloader, signing-key, keystore, TEE or device access.
- No SafetyNet, Play Integrity or hardware-attestation bypass. The legacy `safetynet-fix` repository is excluded from MicroG components, builds, package sets and delivery.
- Keep planning separate from build, signing, publication, namespace promotion and device activation; each stage requires its own authorized adapter and evidence.

## Current implementation boundary

The existing `integrations/microg/package-set.schema.json` and APK validator remain the Android-specific package-set adapter. They are not the global capability contract. The platform-neutral request/result schemas in this directory define the KPort handoff and target status model; they do not assert that every target currently has an executable MicroG adapter.

The current BDFS MicroG work is the target/environment/userspace and blended-namespace foundation. The current KPort Android package-set work validates a contract but has not built, signed, published or installed APKs. Non-Android adapters, MicroG upstream portability changes, real target builds, target-native package publication, runtime activation and acceptance tests remain implementation milestones. Do not mark a target `supported` until those gates pass.
