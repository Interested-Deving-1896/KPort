# Four Agnostic Kit Engines: KPort consumer contract

**Status:** versioned evidence-consumption contract and offline fixtures; no provider runtime dependency is activated.
**Tracking:** KPort #48, #57, #63; FSA #1758; IES #34.

## Purpose

KPort consumes provider-neutral, versioned evidence from four separately identifiable Agnostic Kit Engines. This is an input contract, not a new engine registry, service discovery system, or runtime orchestrator. The bundle may be assembled by an authorized FSA workflow or supplied by a caller; KPort validates it before using it in a package plan.

## Four engine responsibilities

| Engine | Evidence KPort may consume | KPort interpretation |
|---|---|---|
| Agnostic Software Development Kit Engine | Language/toolchain versions, compiler/linker, build tools, build/test environment, reproducibility metadata | Build recipe/toolchain selection and source-build prerequisites |
| Agnostic Platform Development Kit Engine | Platform SDK/API level, headers, sysroot, target triple, platform emulator/device profile | Target platform compatibility and cross-build constraints |
| Agnostic Software Runtime Kit Engine | Language VM/interpreter, shared libraries, runtime dependencies, ABI/runtime compatibility | Package runtime dependency closure and runtime compatibility |
| Agnostic Platform Runtime Kit Engine | OS services, platform interfaces, lifecycle/storage/device integration and platform runtime qualification | Target runtime constraints; never a mount or host-mutation authorization |

Each engine remains separately versioned and authoritative for its own facts. Shared contract libraries may be reused, but the four engines must not be collapsed into a fifth umbrella engine.

## KPort ownership boundary

KPort remains authoritative for package recipes, package metadata, dependency resolution, package format/backend behavior, package build validation and package-artifact qualification. It maps verified engine evidence to its own target profiles. It does not rewrite provider evidence or claim that a package is runtime-supported merely because compilation succeeded.

BDFS owns source identity/provenance, filesystem semantics, artifact integrity and rootfs/image qualification. IES owns Incus/platform-provider discovery and orchestration. FSA coordinates authorization, immutable revisions, workflow bindings and cross-project evidence. No layer may infer authorization from capability presence.

## Contract

Schema: contracts/kit-engines/v1/kport-evidence.schema.json
Positive fixture: tests/contracts/kit-engines/fixtures/neon-linux-native.json
Negative fixture: tests/contracts/kit-engines/fixtures/invalid-runtime-promotion.json

The bundle contains four independent engine records, target tuple, package artifact class and provenance. Unknown, stale, missing, malformed or incompatible evidence must be retained as unknown/unsupported and must not silently select a package backend. KPort can use incomplete evidence for an advisory dry-run only when the missing fields are clearly surfaced; it must not promote unsupported or unknown facts to verified support.

## State and claim separation

- declared: provider describes a capability;
- detected: an environment observation exists;
- available: provider reports it can be used in this context;
- verified: a stated test/evidence method passed for the exact target tuple;
- degraded: partial capability with known limitations;
- unsupported/unavailable/unknown: not usable as a positive compatibility claim.

Build success, package install success, native runtime test, driver validation and verified distribution support are separate claims. A successful SDK/toolchain build does not establish software runtime or platform runtime compatibility.

## Android and cross-platform package policy

Use the IES Android/AOSP FUSE profile as platform evidence: [IES Android FUSE and storage contract](https://github.com/Interested-Deving-1896/Incus-Engine-Subsystem/blob/main/docs/platform/android-fuse-storage.md) and [profile schema](https://github.com/Interested-Deving-1896/Incus-Engine-Subsystem/blob/main/schemas/platform/android-fuse/v1/profile.schema.json). Map Android API level, Bionic ABI, kernel/FUSE feature, MediaProvider/scoped-storage policy, SELinux mode/domain, mount namespace and privilege requirements into the Platform Development Kit and Platform Runtime Kit evidence slots. Keep the profile's evidence state and source revision intact; do not translate Trade Federation test readiness into ordinary-app capability.

Android API/ABI/kernel/SELinux/scoped-storage facts are platform evidence. They do not grant mount authority. APK, AAB and AAR remain distinct package artifact classes; AOSP system images, boot images and complete rootfs images are not app packages. KDE Neon DEB/Pacstall outputs must not be relabeled as Android artifacts.

## Existing KPort implementation mapping

- Existing Pacstall/pacscript generation and package metadata remain the package recipe/backend layer.
- Existing kport-toolchain.sh remains a toolchain implementation and should be wrapped by a versioned SDK-engine evidence adapter rather than duplicated.
- Existing CPU/GPU/NPU detection remains observation input; detection does not imply a usable driver/backend or enable acceleration.
- Existing runtime helpers remain KPort package/runtime behavior; they are not a replacement for the distinct Software Runtime Kit or Platform Runtime Kit evidence.

## Safety

This contract and fixtures are offline-only. It does not install packages, execute third-party build scripts, activate runtimes, install drivers, mount filesystems, access signing keys, publish packages, upload to app stores, deploy to devices, mutate Incus hosts, update mirrors or dispatch privileged workflows. Any such operation requires its own authorization and policy gate.

## Next gates

1. Map real provider outputs to this schema without assuming APIs exist before they are published.
2. Add read-only inspect/plan/verify consumption to KPort CLI without changing existing Pacstall behavior. **Implemented in this PR:** `kport engine-evidence inspect|plan|verify <bundle.json>` validates the versioned schema; `inspect` summarizes evidence, `plan` reports gaps, and `verify` fails closed unless all four engines and package claims meet the local policy. The command is read-only and requires `python3-jsonschema`; it never registers engines or invokes package/provider operations.
3. Add mock providers and negative tests for stale revisions, target mismatch, missing runtime evidence and ABI mismatch.
4. Add a non-publishing artifact-to-package-validation fixture through the existing KPort backend.
5. Require independent review before provider registration or lifecycle promotion.
