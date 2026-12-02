# KPort MicroG capability and package integration

KPort treats MicroG as a **platform-agnostic capability across its stack**, not as an Android APK-only feature. The capability can be requested at repository admission, package/dependency resolution, integration, build/compile/package, artifact staging, and release-engine stages. Every request is resolved against an explicit target and immutable source revision.

Start with [Platform-Agnostic Architecture](PLATFORM-AGNOSTIC-ARCHITECTURE.md), then use the platform-neutral [capability request schema](capability-request.schema.json) and [capability result schema](capability-result.schema.json) for the KPort handoff. The result is resolved per target and per MicroG component.

## Important compatibility boundary

The goal is runtime-agnostic MicroG core plus explicit OS adapters, not merely hosting Android MicroG inside more Android runtimes. GmsCore should separate reusable service/domain logic from Android framework bindings and expose neutral contracts; native adapters implement host facilities for each supported OS. Android remains the compatibility adapter for Android framework/Play Services APIs and arbitrary Android apps. Those Android-facing surfaces still require an Android-compatible API environment, but native MicroG capabilities must not require a complete Android runtime when a qualified native adapter exists. Runtime/container/VM hosting is an optional compatibility route.

The [GmsCore runtime-agnostic architecture proposal](https://github.com/Interested-Deving-1896/GmsCore/pull/1) defines the migration stages. It is documentation-only at present; module extraction and native adapters remain to be implemented and qualified. KPort reports one of `supported`, `partial`, `adapter-required`, `unsupported`, or `blocked` per capability and target. Unsupported targets continue their ordinary build/release without MicroG; no false compatibility claim is made.

## Upstream sources

| Project | Role | KPort treatment |
|---|---|---|
| [microG GmsCore](https://github.com/microg/GmsCore) | FLOSS compatibility services for apps designed for Google Play Services | Primary upstream component; pin exact source revision and select only for a compatible runtime |
| [microG UnifiedNlp](https://github.com/microg/UnifiedNlp) | Plugin-based network location provider | Optional component; backend choice and API compatibility are target-specific |
| [Interested-Deving-1896/safetynet-fix](https://github.com/Interested-Deving-1896/safetynet-fix) | Legacy SafetyNet workaround research | Historical reference only; excluded from components, builds, package sets and delivery |

MicroG upstream repositories remain authoritative. KPort must not silently fork, rewrite, vendor, or substitute upstream sources. Repository existence does not establish current maintenance or support; re-check upstream status before qualification.

## Ownership

- **FSA** owns repository admission, immutable source/revision pinning, authorization, release orchestration, workflow lifecycle and cross-repository evidence correlation.
- **BDFS** owns target capability discovery, environment/userspace composition, build provenance/verification and Btrfs/DwarFS blended-namespace semantics where BDFS builds the target.
- **KPort** owns MicroG capability request/result contracts, package selection/dependency policy, target-native package metadata, validation, repository publication and delivery.
- **MicroG upstream/build adapters** own the actual platform binding and reproducible component build for their supported targets.
- **OS/ROM/runtime adapters** own activation, permissions, IPC/service lifecycle and acceptance testing.

No duplicate package manager, environment manager, namespace implementation or release orchestrator is introduced. KPort consumes documented BDFS/FSA interfaces and must not guess engine APIs or mutate BDFS namespaces.

## Android APK adapter

The Android-specific [package-set schema](package-set.schema.json), example, and `validate-package-set.py` validator remain the first concrete delivery adapter. It requires package identity/version, safe relative APK path, SHA-256, signing-certificate SHA-256, pinned source commit, BDFS artifact reference and `qualification: verified`.

The example intentionally contains no APKs and remains `contract-only`. It does not claim that packages have been built, signed, published or installed. Pacstall is a Linux package workflow, not an Android APK installer. APK is not the universal MicroG package format.

Validate the Android package-set example offline:

~~~sh
python3 integrations/microg/validate-package-set.py \
  integrations/microg/package-set.example.json
python3 -m unittest discover -s integrations/microg -p 'test_*.py' -v
~~~

## Release-engine behavior

Any Git project intentionally admitted to a KPort release path can request MicroG capability resolution, regardless of which KPort stage receives it. The request must carry repository identity, immutable commit, admission evidence, release intent and an authorized target matrix. A repository merely mirrored, indexed, synchronized or present in KPort is not automatically executable or authorized for build/publication.

The resolver emits a per-target result and evidence references. A target proceeds only when its required APIs, adapter, source provenance, licensing, artifact verification and release authorization are satisfied. A missing adapter stops MicroG work for that target without silently changing the ordinary OS/project release. A policy/provenance/signature failure blocks promotion.

## BDFS blended namespace and artifact handoff

For BDFS-backed targets, the shared logical namespace is:

`var/lib/bdfs/namespaces/microg/<target_id>/`

BDFS defines the Btrfs writable upper and DwarFS read-only lower. Only verified immutable artifacts may enter the lower layer. Mutable target-specific configuration/state belongs in the upper layer. KPort consumes exact target IDs and BDFS artifact references; it does not mount or mutate the namespace.

## Safety and trust

This integration does not implement or operationalize bypasses of SafetyNet, Play Integrity, hardware-backed key attestation, app/device integrity checks or other trust controls. The `safetynet-fix` fork is not a MicroG component and must never be automatically built, bundled, installed or invoked. Compatibility limitations and attestation results must be reported honestly.

Discovery/planning does not execute untrusted source. Build, signing, publication, namespace promotion and device activation are separate gated stages requiring explicit authorization and evidence. No implicit root, bootloader, keystore, TEE or device access is granted.

## Current implementation status

- Platform-neutral request/result contracts and architecture are documented in this directory.
- Android APK package-set contract and offline validator are implemented.
- BDFS target/environment/userspace and blended-namespace planning is tracked in the BDFS MicroG PR.
- Real upstream portability work, non-Android runtime adapters, reproducible builds, verified artifacts, target-native publication, runtime activation and target acceptance tests remain outstanding.
- Do not report a target as `supported` until the corresponding component/API and runtime acceptance gates pass.
