# KDE Neon APT repository catalog

The read-only catalog at `config/apt-repositories.yml` is distinct from `config/repositories.yml` (Git overlays) and `config/sources.yml` (source/build inputs). Its schema is `docs/integrations/schemas/apt-repository-catalog-v1.schema.json`.

KDE Invent is recorded as canonical upstream; KDE's GitHub repository is the public mirror; Interested-Deving-1896 is the downstream working fork; the OpenOS GitLab project is a downstream mirror. A point-in-time Neon/unstable comparison records the KDE GitHub upstream and user fork at the same commit (0324e72), while the OpenOS GitLab mirror is one commit behind (301199c). That single upstream commit changes the two AppStream metainfo files by adding Japanese localized names and summaries. The audit is recorded in mirror_audit; it does not imply parity on other branches. Direct Invent content was not independently audited in this pass.

The inspected `neon-repositories` Debian source package defines optional Mozilla Firefox and Ubuntu ddebs integrations. It does not define the full Neon archive-channel matrix. The catalog therefore models User, Testing, Developer Stable and Developer Unstable separately from Mozilla and ddebs.

Trust remains `unknown` until key fingerprints are independently established and Release/InRelease signatures verified. Empty architecture lists make no architecture assertion. Optional repositories are disabled by default. The Mozilla pin (Firefox, origin `packages.mozilla.org`, priority 1000) is preserved.

This is metadata only: do not install keys, write APT source files, run `apt-get update`, or activate repositories based solely on this catalog. Upstream maintainer scripts are executable lifecycle code and must never be sourced or executed by metadata parsers. No privileged Discover mutation is introduced.
