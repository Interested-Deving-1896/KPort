# KPort MicroG APK package integration

KPort is the APK package metadata and delivery boundary for MicroG components
selected and built by BDFS. This integration is a package-set engine contract;
it does not turn Pacstall/pacscript into an Android APK installer and does not
duplicate BDFS Android build qualification.

## Upstream sources

| Project | Role | KPort/BDFS treatment |
|---|---|---|
| [microG GmsCore](https://github.com/microg/GmsCore) | FLOSS compatibility services for apps designed for Google Play Services | Primary component; BDFS pins the exact source revision and target |
| [microG UnifiedNlp](https://github.com/microg/UnifiedNlp) | Plugin-based network location provider | Optional component; backend choice is separate and target-specific |
| [Interested-Deving-1896/safetynet-fix](https://github.com/Interested-Deving-1896/safetynet-fix) | Legacy SafetyNet workaround research | Historical reference only; excluded from package selection, builds, and delivery |

MicroG upstream repositories remain authoritative. BDFS owns source revision
pinning and Android target planning. KPort must not silently fork, rewrite,
vendor, or substitute upstream sources. Re-check upstream release and
maintenance state before qualifying a component; repository existence alone
does not establish current support.

## Ownership

- **BDFS** owns Android target/environment/userspace planning, source build
  qualification, artifact production, provenance, signature verification,
  and the Btrfs/DwarFS blended namespace.
- **KPort** owns APK package-set metadata, package selection/dependency policy,
  package validation, repository publication, and package delivery through an
  Android-capable adapter. Pacstall remains a Linux package workflow and is
  not used as an APK installer.
- **FSA** owns source orchestration, authorization, workflow lifecycle, and
  evidence correlation.
- **BDFS environment and userspace engines** remain authoritative for their
  respective directories and lifecycle.
- The Android ROM/userspace owner owns partition mapping, privileged
  permissions, signing policy, and device-level acceptance.

## Package-set contract

`package-set.schema.json` describes a target-specific package set. Every
deliverable APK must carry its package name/version, safe relative APK path,
SHA-256 digest, signing-certificate SHA-256, pinned 40-character source
commit, BDFS artifact reference, and `qualification: verified`.

The validator rejects:
- unverified or incomplete package metadata;
- absolute paths, traversal, non-normalized paths, and Windows separators;
- duplicate package IDs, Android package names, or APK paths;
- invalid hashes/source revisions and unsupported ABIs;
- a `ready-for-verified-artifacts` set with no packages;
- package entries in the `contract-only` example state.

Validate the example offline:

~~~sh
python3 integrations/microg/validate-package-set.py \
  integrations/microg/package-set.example.json
python3 -m unittest discover -s integrations/microg \
  -p 'test_validate_package_set.py' -v
~~~

The example intentionally contains no APKs and uses `adapter_state:
contract-only`. It does not claim that MicroG packages have been built,
signed, published, or installed.

## BDFS blended namespace and handoff

The shared logical namespace is:

`var/lib/bdfs/namespaces/microg/<target_id>/`

BDFS defines the Btrfs writable upper and DwarFS read-only lower. Only
verified immutable APK artifacts may enter the lower layer. The namespace
also carries target manifest, component plan, artifact, and evidence
references. KPort consumes the exact target ID and BDFS artifact references;
it must not mount or mutate the namespace itself.

The intended handoff is:

1. BDFS environment/userspace engines declare the target and their owned
   directories; MicroG discovery/planning remains read-only.
2. BDFS pins MicroG component source commits and validates Android API,
   ROM, ABI, and signing/privilege compatibility.
3. A future authorized BDFS build adapter produces APKs and provenance,
   verifies package signatures and hashes, and records target qualification.
4. KPort validates a package-set manifest and the immutable BDFS artifact
   references before making packages available through a supported Android
   delivery adapter.
5. The ROM owner maps packages into its own partitions/permissions and runs
   emulator/device acceptance tests; evidence is returned without changing
   the meaning of the BDFS qualification state.

This PR defines the package contract and its offline validator. It does not
yet fetch or build upstream source, create APK artifacts, verify APK contents
against a live keystore, mount BDFS, publish a repository, install packages,
or prove ROM/device compatibility. Those require the corresponding BDFS and
ROM adapter interfaces and real verified artifacts.

## SafetyNet / Play Integrity boundary

The supplied `safetynet-fix` fork describes Android 8–11-era modifications
intended to defeat hardware-backed SafetyNet attestation. It is not a MicroG
component and is not included in the component catalogue. KPort must never
automatically build, bundle, install, or invoke it.

This integration does not implement or operationalize bypasses of SafetyNet,
Play Integrity, hardware-backed key attestation, app/device integrity checks,
or other trust controls. It may report compatibility limitations and
attestation results honestly, but must not falsify or circumvent them.
MicroG integration does not guarantee compatibility with every
Google-dependent application or any device-integrity verdict.
