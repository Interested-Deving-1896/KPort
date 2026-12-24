# Agnostic Application Project Engine — KPort adapter

## Purpose

KPort consumes the shared Agnostic Application Project manifest and converts validated project metadata and BDFS build outputs into reproducible KPort/Pacstall package definitions. KPort remains the package/repository and dependency-resolution authority; it does not become a second build system.

## ProjectCenter target

Initial upstream: [Interested-Deving-1896/apps-projectcenter](https://github.com/Interested-Deving-1896/apps-projectcenter), branch `master`. It is GNUstep ProjectCenter, an IDE implemented with Objective-C and GNUstep makefiles. It contains Framework and Modules subprojects and module categories including Editors, Parsers, Debuggers, Preferences and Projects. Upstream documentation requires GNUstep core. The upstream `COPYING` declares GPL-3.0; preserve notices and package license metadata accordingly.

## KPort responsibilities

- Import and validate the shared project manifest and pinned source provenance.
- Map project dependencies to KPort package dependencies and build/runtime/test scopes.
- Generate Pacstall packaging metadata from a reviewed build recipe, not by executing arbitrary project-provided commands.
- Consume BDFS build artifacts or invoke a registered reproducible build backend where policy permits.
- Generate architecture-specific package variants only where the artifact ABI and dependency closure are verified.
- Record source revision, patches, build environment, license expression, artifact hashes and package metadata.
- Run package validation, install/remove tests in disposable environments, and repository-index validation before publication.

## GNUstep package profile

The initial profile should model GNUstep core as a build/runtime dependency as appropriate to the selected packaging split, GNUstep make as a build dependency, and ProjectCenter's Framework/Modules subprojects as one source build with explicit output/package boundaries. Do not invent package names or versions: resolve them from the active KPort package database and target distribution.

## Shared contract and safety

The canonical schema is `schemas/agnostic-app-project/v1/project.schema.json`. Keep source import, build, package generation, package testing and repository publication as separate gated stages. A package build does not automatically publish to a live repository. Preserve GPL-3.0 obligations and source correspondence for distributed binaries.

## Artifact admission and package isolation

KPort must not treat a build plan or a file labelled as an artifact as proof
that a build ran safely. Before package generation, require a BDFS attestation
that binds the exact source commit, manifest digest, adapter version, guest
image/policy digest, toolchain identity, target architecture and output SHA-256
digests. Reject missing, unsigned or mismatched attestations according to the
configured trust policy; do not infer authenticity from a source pin alone.

Package build, install and removal tests must run in disposable, unprivileged
roots with no repository publication credentials or host package-manager
socket. Keep package outputs quarantined until dependency closure, file
ownership, license/source correspondence and install/remove checks pass.
Repository publication remains a separate explicit approval gate. Until the
BDFS VM attestation interface and KPort package-test backend are implemented
and exercised, this adapter remains plan-only and must not claim package
validation has occurred.

## Explicit BDFS evidence admission step

The plan places `verify-bdfs-attestation-and-host-evidence` before
`consume-attested-bdfs-artifacts`. This is an ordered gate, not an implemented
cryptographic verifier: KPort must not treat a structurally valid host report,
fixture, source pin, or plan as authenticated evidence. The verifier must
independently authenticate the BDFS attestation and host identity, bind the
source/manifest/toolchain/guest-image/policy/architecture and output digests,
and reject missing, stale, unsigned, or mismatched evidence.

## Structural artifact inventory contract

`scripts/artifact_evidence.py` validates a proposed BDFS artifact inventory's
shape, immutable source/manifest identifiers, relative canonical paths,
SHA-256 formatting, regular-file declarations, link metadata, unique paths,
and resource limits. Its adversarial tests are in
`tests/contract/test_artifact_evidence.py`.

The validator always returns `signature_verified=false`,
`host_identity_verified=false`, and `build_eligible=false`. It does not
authenticate BDFS, verify digests against file bytes, validate a signature, or
prove host observations. It is an input-contract gate only. Until a trusted
cryptographic verifier and disposable package-test backend exist, KPort
remains plan-only: no package recipe, build, install/remove test, or
publication is authorized by this contract.
