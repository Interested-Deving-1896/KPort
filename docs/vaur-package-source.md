# VAUR package-source integration

KPort is a KDE Neon/Pacstall package platform. VAUR is a separately maintained
Verified Arch User Repository. This integration treats VAUR as a **security-evidence
provider and optional Arch-family source**, not as a replacement for KPort's native
Debian/Ubuntu/KDE Neon package sources.

## What is included

- `config/vaur-source.json`: provider identity, upstream and fork references,
  snapshot schema, freshness policy, and consumer safety rules.
- `scripts/kport/vaur-catalog-audit.py`: dependency-free, offline snapshot validator.
- `tests/test_vaur_catalog_audit.py`: regression coverage for provenance, status,
  pin policy, metadata reproducibility, duplicate entries, and exception handling.

## Snapshot contract

The validator consumes a local JSON file with this top-level shape:

```json
{
  "schema": "kport.vaur-package-evidence.v1",
  "source": {
    "repository": "bflycomputer/vaur",
    "commit": "5b6057d61fa5f0120ad89f87f09040ad0d5b8d48",
    "retrieved_at": "2026-12-19T12:00:00Z"
  },
  "packages": [{
    "name": "example",
    "status": "safe",
    "architectures": ["x86_64", "aarch64"],
    "metadata_reproducible": true,
    "source_pin_policy": "pinned",
    "reviewed_by": ["reviewer"],
    "review_score": 2
  }]
}
```

Allowed source pin policy values: `pinned`, `vcs_exception`,
`maintainer_approved_exception`, and `unknown`. A maintainer-approved exception
requires KPort-side review. Unknown pin state and non-reproducible metadata also
require review. A `held` package is never promoted by this adapter.

The score is preserved as evidence only. It is not a universal threshold and does
not override VAUR's status, a human review requirement, KPort's own build policy,
or local platform compatibility checks.

## Safety boundaries

This first integration is intentionally snapshot-only and offline. It does not
assume undocumented RPC methods, call the VAUR service, clone the full repository,
download PKGBUILDs, run package recipes, install packages, write to pacman/Pacstall,
or automatically add packages to a KPort overlay. A valid report is not an install
authorization.

## Upstream references

- https://github.com/bflycomputer/vaur
- https://github.com/Interested-Deving-1896/vaur
- https://vaur.butterfly.so/

The upstream README describes VAUR as a drop-in AUR replacement for Arch and
Arch-derived systems, with reproducible `.SRCINFO` and pinned downloads for
non-VCS packages. KPort retains its own source/build model and applies these
integrity signals only where a VAUR package is explicitly selected for evaluation.
