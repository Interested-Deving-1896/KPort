# KPort ARPE → BDFS fixture job handoff v1

## Purpose

`arpe export-bdfs-job` converts an already imported and verified KPort release into the BDFS v1 build-job JSON contract proposed in [BDFS PR #284](https://github.com/Interested-Deving-1896/btrfs-dwarfs-framework/pull/284).

This closes the metadata handoff between KPort source admission/import and the BDFS job-contract boundary. It is deliberately **fixture-only**: the emitted record always has `mode=fake-builder-contract` and `execution_authorized=false`. It does not dispatch work, invoke Incus, run a compiler, call the BDFS daemon, or create an artifact.

## Inputs and binding

The command requires:

- The same admitted KPort record used for `arpe import-admitted`.
- The imported release directory containing `arpe-release.json`.
- Explicit recipe ID/version/SHA-256 and toolchain name/version/SHA-256.
- Explicit target OS and libc, combined with architecture/triple/ABI taken from the admitted record.
- Explicit timeout, memory and disk limits.
- A new output filename; existing files are never overwritten.

Before writing, ARPE validates the admission record, re-verifies every file in the release directory, and checks that package, credential-free Git source, immutable admitted revision and release manifest agree. The BDFS `source_manifest_sha256` is computed over the exact bytes of `arpe-release.json`, not a re-serialized object.

The resulting job binds:

- Git repository, resolved commit and tree;
- exact source-manifest digest;
- recipe and toolchain identities;
- target triple, OS, architecture, ABI and libc;
- fixture-only isolation policy and explicit resource limits.

The BDFS v1 shape has no field for a digest of the KPort admission record or its policy/evidence envelope. The exporter validates the admission record locally but cannot transmit that decision proof in this contract version. A future BDFS contract should add a typed KPort admission provenance block (including the admission-record digest, Pacscript digest and policy revision) before operational dispatch is considered.

The command rejects malformed identifiers/digests, invalid resource bounds, symlinked release directories/manifests, unverified release contents, package/source/revision drift and output overwrite attempts. Because BDFS job v1 has no fields for KPort CPU/GPU minimums or non-declared qualification states, this exporter also refuses those admissions rather than silently dropping hardware/qualification requirements. It also rejects SSH URLs with a username because the current BDFS v1 validator rejects URL usernames.

## Example

```sh
arpe export-bdfs-job \
  --admission /tmp/kport-admission.json \
  --release-dir /mnt/bdfs-blend/packages/kf6-karchive/<resolved-commit> \
  --job-id kf6-karchive-fixture-001 \
  --recipe-id rust-cargo --recipe-version 1.0.0 --recipe-sha256 <64-hex-digest> \
  --toolchain-name rustc --toolchain-version 1.84.1 --toolchain-sha256 <64-hex-digest> \
  --os linux --libc glibc \
  --timeout-seconds 3600 --memory-mb 4096 --disk-mb 8192 \
  --output /tmp/kf6-karchive-bdfs-job.json
```

All recipe/toolchain digests and resource values are operator-supplied; the command does not infer or claim that a toolchain or recipe has been qualified.

## Execution boundary

The generated JSON is a handoff fixture only. BDFS PR #284 currently defines a fake-builder-only contract, and BDFS PR #336 defines an offline Incus VM qualification contract with execution disabled. Neither proves a live builder or disposable VM executor. FSA's canonical authorization/workflow binding and a BDFS-owned, independently qualified executor remain prerequisites before any real build can be dispatched.

No Pacscript is evaluated, no source is rebuilt, no namespace is modified by this command, and no signing, publication, deployment, installation or mirror propagation is performed.
