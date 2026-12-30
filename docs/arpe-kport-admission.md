# KPort → ARPE package admission contract

This document defines the deliberately narrow first hand-off from KPort package
policy into ARPE. It complements, and does not replace, the Pacscript format.

## Why admission is explicit

KPort pacscripts use standard Pacstall variables: `pkgname`, `pkgver`,
`pkgdesc`, `url` (upstream homepage), `source` (download/source locations),
and `sha256sums`. KPort extensions include `KCATEGORY`, `KNEON_CHANNEL`,
`KCPU_MIN`, `KGPU_MIN`, `KNPU_MIN`, `KSLOT`, and `KUSE`.

Neither `url` nor an arbitrary `source[]` entry proves that a package is
backed by a Git repository. A source archive is not silently reinterpreted as
Git, and a homepage is never promoted to a clone URL. Pacscripts are executable
shell and this admission validator never sources or evaluates them.

## Contract

The versioned JSON Schema is
[`arpe/schemas/kport-admission-v1.schema.json`](../arpe/schemas/kport-admission-v1.schema.json).
Each record pins:

- package name/version/category and the exact pacscript path plus SHA-256;
- an explicitly declared Git URL and full immutable Git object ID (40 or 64 hex);
- architecture, target triple, ABI, CPU/GPU minimums and qualification state;
- the explicitly selected Pacstall/deb backend and its version;
- an affirmative admission decision, policy revision and evidence references.

The current adapter admits only the Pacstall-to-deb backend. Other backends,
archive-only sources, floating branches/tags, missing target details, unknown
architectures and non-admitted policy decisions fail closed. A later adapter
can add a new backend through a separately versioned contract revision.

## Validation

Run without executing package scripts or accessing the network:

```sh
python3 arpe/scripts/validate-kport-admission.py path/to/admission.json
python3 -m unittest discover -s tests -p 'test_arpe_admission.py' -v
```

The validator checks the structural safety subset needed by the adapter. The
JSON Schema is the normative shape. A valid record is an input validation
result only; it does not authorize a build, execute Cargo, create a BDFS
namespace, sign, publish, deploy, or propagate mirrors.

## Remaining integration work

- Bind the validator into the KPort CLI and exact-head CI.
- Produce admission records from reviewed package metadata and target-policy
  evidence; do not synthesize Git URLs or qualification states.
- Extend ARPE's CLI to accept and verify this contract while retaining the
  existing explicit source/revision interface for lower-level import.
- Map the admitted target/backend into the BDFS job contract and require a
  BDFS-owned disposable executor before any build.
- Add license/SBOM and provenance collection, then independent review.
