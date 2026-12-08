# KPort ↔ BDFS namespace bridge

This adapter implements the KPort side of the Stage3/BDFS exchange contract.
It is intentionally metadata-only and does not replace KPort's Pacstall
package manager or ChromiumOS Portage/eBuild.

## Directionality

- **BDFS → KPort:** reads JSON descriptors from
  `<existing-BDFS-mount>/exchange/kport/outbound`. Only descriptors with
  `trust_state=eligible` and `license_status=reviewed` are emitted to the
  local KPort acceptance report. Quarantined or merely verified artifacts
  are not accepted for downstream use.
- **KPort → BDFS:** statically parses literal metadata assignments from
  human-reviewed `packages/**/*.pacscript` files and writes a quarantined
  catalog record to `<existing-BDFS-mount>/exchange/kport/inbound`.

## Commands

Run from a checked-out KPort repository:

```sh
python3 scripts/bdfs-namespace-bridge.py export-metadata \
  --namespace-root /path/to/existing/bdfs-blend \
  --source-revision FULL_40_CHARACTER_KPORT_COMMIT_SHA \
  --confirm-write

python3 scripts/bdfs-namespace-bridge.py consume-artifacts \
  --namespace-root /path/to/existing/bdfs-blend \
  --output ./build/bdfs-eligible-artifacts.json
```

The mount path must already be managed and mounted by BDFS. Before either direction reads or writes, the adapter checks the supplied path against the mount table (by default `/proc/self/mountinfo`) and requires an exact active `bdfs_blend` or `fuse.fuse-overlayfs` mount. Fixture tests use a synthetic mount table. The inbound and
outbound directories must already exist; this tool does not mount, create
namespace directories, or change BDFS object state. The export requires an
explicit write confirmation and an immutable KPort commit SHA. It creates a
new file exclusively and never overwrites an existing record.

## Parser and trust boundaries

Pacscripts are shell programs. This adapter **never sources or executes them**.
It extracts only quoted scalar assignments and quoted array entries for the
documented metadata keys. Dynamic metadata, command substitutions, variable
expansions, malformed arrays, symlinks and missing required fields fail closed.
Other shell statements (including build/package functions) are ignored.

Every KPort-originated record is marked `quarantined`; BDFS must independently
validate the package digest, immutable KPort source revision, license,
metadata and policy before any promotion. KPort cannot mark its own records
verified or eligible and cannot write BDFS artifact objects.

The BDFS → KPort reader validates required descriptor fields and SHA-256
syntax, then accepts only BDFS-marked eligible, license-reviewed records. It
does not download artifacts, verify artifact bytes, build packages or install
anything. A separate KPort package workflow must perform its own compatibility,
signature/provenance and target checks before any future package action.

## Current scope

This is a local filesystem exchange adapter, not a network daemon or live
cross-host transport. It does not establish mount identity cryptographically;
the operator must provide the existing BDFS-managed mount root. CI tests use
temporary fixtures only. No live BDFS namespace or package installation is
accessed by these tests.
