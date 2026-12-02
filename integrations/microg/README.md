# KPort MicroG APK package integration

KPort is the package metadata and delivery boundary for MicroG APKs selected
and built by BDFS. This integration adds a versioned package-set contract; it
does not turn Pacstall/pacscript into an Android APK installer and does not
duplicate BDFS build qualification.

## Ownership

- BDFS owns Android target/environment/userspace planning, source build
  qualification, artifact production, provenance, signature verification,
  and the blended namespace.
- KPort owns package-set metadata, dependency/selection policy for deliverable
  APKs, repository publication and package delivery through its existing
  package workflows.
- FSA owns source orchestration, authorization, workflow lifecycle, and
  evidence correlation.
- The Android ROM/userspace owner owns installation paths, privileged
  permissions, signing policy, and device-level acceptance.

## Package-set contract

package-set.schema.json describes a target-specific package set. Every
deliverable APK must carry its package name/version, relative APK path,
SHA-256 digest, signing-certificate SHA-256, pinned source commit, and BDFS
artifact reference. Only artifacts already qualified as verified are valid
package entries. Empty package sets are valid declarations while the BDFS
build/signature pipeline is not yet connected.

Validate the example offline:

~~~sh
python3 integrations/microg/validate-package-set.py \
  integrations/microg/package-set.example.json
~~~

The example intentionally contains no APKs and uses adapter_state
contract-only. It does not claim that MicroG packages have been built,
signed, published, or installed.

## Handoff

BDFS publishes a verified artifact plus provenance and target compatibility
evidence into the declared MicroG namespace. KPort consumes that immutable
artifact reference, validates package metadata and signing identity, and
publishes through its package delivery interface. No copy into an Android
system partition is performed by this contract. The downstream ROM adapter
must explicitly map accepted packages into its own partition and permission
model.

No SafetyNet/Play Integrity bypass, signature spoofing, device integrity
circumvention, or privileged installation is implemented by this integration.
