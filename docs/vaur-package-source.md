# VAUR package-source integration: KDE-first scope

KPort is a KDE-first project. Its VAUR adapter is deliberately restricted to
packages with explicit evidence that they provide Qt, QML, KDE Frameworks,
Plasma, or KDE application/integration functionality. VAUR's broader Arch/AUR
catalog is **not** imported wholesale.

## Scope contract

Every candidate package must declare both:

- `kport_scope`: one of `qt_framework`, `qml_module`, `kde_framework`,
  `kde_application`, `plasma_component`, or `kde_integration`.
- `technologies`: a non-empty list drawn from Qt, QML, Kirigami, KDE Frameworks,
  Plasma, KWin, KDE Gear, KDE Connect, and KDE Neon.

Missing scope evidence is `review_required`; explicit non-allowlisted or generic
Arch packages are `excluded_out_of_scope`. VAUR `held` status takes precedence
and remains `held` even when KPort scope metadata is missing or out of scope.
Package names and descriptions alone are not sufficient evidence. This avoids treating every package that happens to
mention Qt as a KDE application, while allowing Qt framework and QML modules
that are direct KPort ecosystem dependencies.

This is a KPort-side evidence contract, not an upstream VAUR field claim:
`kport_scope` and `technologies` must be supplied by a trusted catalog-curation
step and reviewed. The current VAUR snapshot does not provide a verified
structured KDE classification for every package.

## Snapshot and security evidence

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
    "review_score": 2,
    "kport_scope": "kde_framework",
    "technologies": ["KDE Frameworks", "Qt"]
  }]
}
```

Allowed source pin policy values: `pinned`, `vcs_exception`,
`maintainer_approved_exception`, and `unknown`. A maintainer-approved
exception, unknown pin state, non-reproducible metadata, or stale snapshot
requires consumer review. A `held` package is never promoted. VAUR's review
score is evidence only and never overrides package status or KPort policy.

## Safety and source boundaries

This integration is snapshot-only and offline. It does not assume undocumented
RPC methods, call the VAUR service, download or execute PKGBUILDs, install
packages, write to pacman/Pacstall, or automatically add packages to a KPort
overlay. A valid report is not an install authorization.

KPort's KDE Neon, Debian/Ubuntu, and Pacstall source definitions remain
independent and unchanged. VAUR is an optional Arch-family evidence/source
provider only for the allowlisted KDE/Qt/QML scope; it does not become KPort's
general Arch package manager.

## Upstream references

- https://github.com/bflycomputer/vaur
- https://github.com/Interested-Deving-1896/vaur
- https://vaur.butterfly.so/
