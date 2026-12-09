# KDE upstream mirror and kde-builder integration

This document defines how KPort consumes the KDE upstream synchronization work
coordinated by Fork-Sync-All (FSA).

## Ownership boundaries

- FSA owns scheduled synchronization of KDE Neon repositories and KDE group
  repositories from KDE Invent into the configured OpenOS GitLab mirror hierarchy.
- KPort consumes reviewed, pinned repository metadata and source snapshots. It
  does not need the FSA GitLab write token and must not become another mirror
  writer.
- KPort's `vendor/kde-builder/` subtree is a separate, reviewed build-tool
  dependency. It is not a mirror of the Neon APT archive and is not a substitute
  for the repository catalog.
- KPort owns package identity, package metadata interpretation, dependency
  planning, and backend-specific package semantics. Discover-facing repository
  queries remain read-only.

## FSA workflows consumed as upstream evidence

| FSA workflow | Responsibility | KPort consumption |
|---|---|---|
| [Sync KDE Neon Mirrors](https://github.com/Interested-Deving-1896/fork-sync-all/actions/workflows/sync-kde-neon-mirrors.yml) | Enumerates projects in the configured Neon mirror group and synchronizes branches/tags from KDE Invent | Use the reviewed upstream revision and mirror provenance recorded with the repository catalog; do not trigger mirror writes |
| [Sync KDE Groups Mirrors](https://github.com/Interested-Deving-1896/fork-sync-all/actions/workflows/sync-kde-groups-mirrors.yml) | Enumerates KDE group projects and synchronizes their branches/tags | Treat mirror state as provenance/evidence for KDE project sources, not as package availability or trust proof |
| [Update kde-builder vendor](https://github.com/Interested-Deving-1896/fork-sync-all/actions/workflows/update-kde-builder-vendor.yml) | Updates FSA's own vendored kde-builder subtree | KPort maintains its own separately reviewed `vendor/kde-builder/` subtree; do not copy FSA's vendor tree or assume its revision is KPort's revision |

## Update and verification policy

1. Record canonical KDE Invent URL, project path, branch/ref, immutable commit
   SHA, downstream mirror URL, observation time, and audit result.
2. Treat KDE Invent as canonical. GitHub/GitLab mirrors are transport and
   availability copies; a matching branch name is not proof of commit parity.
3. Pin vendored source updates to the resolved upstream commit SHA, not a
   moving branch name. The workflow below creates a review branch and pull
   request; it never pushes vendor changes directly to `main`.
4. Require CI, license/provenance review, and a human review of upstream API
   changes before merging. In particular, inspect changes affecting
   `kde_builder_lib/` and reconcile relevant behavior with KPort's
   `lib/build/` adapters.
5. A successful mirror sync or vendor update does not establish archive
   signature trust, package availability, target compatibility, or permission
   to activate an APT source.
6. No automatic source activation, key installation, APT refresh, package
   transaction, privileged Discover operation, or publication is performed.

## Scope

The repository catalog remains the authoritative KPort representation of
Neon APT repositories. The vendored kde-builder code is a build-tool input.
These are separate typed inputs with separate provenance and update reviews.
