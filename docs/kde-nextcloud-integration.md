# KDE and Nextcloud Craft blueprint integration

## Purpose

KPort already tracks KDE Craft blueprints as metadata inputs. This integration keeps the canonical KDE blueprint repository and Nextcloud's downstream fork independently identifiable, reviewable, and reproducible. It does not replace Craft: Craft remains the blueprint interpreter/build system; KPort coordinates source provenance, package policy, dependency planning, downstream overlays, and eventual BDFS consumption.

## Source baseline

The initial audit snapshot is recorded in `config/kde-nextcloud-sources.json`.

| Source | Role | Reviewed revision | Policy |
|---|---|---|---|
| KDE/craft-blueprints-kde | Canonical upstream | `12c0494543cd042202414416ca20e9a026f7fadc` | Selective adoption after review |
| nextcloud/craft-blueprints-kde | Nextcloud downstream fork | `3b364ac4bb83c3c45e77a4492f3631f319a2ae0f` | Preserve downstream history; selective adoption only |

The GitHub comparison of Nextcloud `master` against KDE `master` reported KDE as 275 commits ahead and Nextcloud as 0 commits ahead at the reviewed baseline. This is a point-in-time observation, not a permanent status. Recompute it before proposing any synchronization.

**Never treat the Nextcloud branch as a disposable mirror.** Do not fast-forward, force-push, overwrite, or bulk-copy upstream files into it. Any future reconciliation must classify changes, preserve Nextcloud-specific modifications, and produce a reviewable patch/PR.

## Division of responsibility

- **Craft** interprets blueprints, resolves Craft-native dependencies, and performs the actual source builds.
- **KPort** inventories source repositories and immutable revisions, applies package policy and architecture profiles, validates provenance and licensing, maps selected outputs into Pacstall packages/overlays, and records build evidence.
- **BDFS** consumes qualified packages and integration metadata in its blended namespace and target environments.
- **AAME** owns provider-neutral account-link metadata and capability planning. Neither KPort nor a Craft blueprint may become an identity provider, credential vault, or authorization authority.

Do not assume every Craft blueprint maps one-to-one to a Pacstall package. Keep a reviewed mapping layer and retain the upstream blueprint identity and dependency graph.

## KDE Online Accounts

KDE's legacy KAccounts integration and the newer KOnlineAccounts prototype are distinct implementation generations. KOnlineAccounts describes a D-Bus account service, per-application access, provider/functionality separation, and Nextcloud support, but its own project documentation identifies it as prototype-stage. KPort should package or build it only behind an explicit experimental profile until upstream status, API stability, security model, and target Plasma/Qt compatibility are verified.

Use the system's authoritative account service and secret store. Do not duplicate credentials in KPort, pacscripts, service-menu configuration, build logs, or BDFS account-link manifests. Capability discovery and package planning are safe offline tasks; login, token issuance, secret access, and remote account operations are out of scope for this integration.

## KDE-Nextcloud-Services

The supplied service-menu project is a separate Dolphin/KIO integration, not a replacement for KDE Online Accounts. Its documented features include connecting to an instance, creating public and internal shares, retrieving share links, clipboard management, and disconnecting. The current README describes shell scripts using curl, Zenity, KWallet, and local metadata/log files.

Before packaging or enabling it, audit each script for:
- safe URL parsing and HTTPS enforcement;
- shell quoting, path handling, and injection resistance;
- KWallet entry naming, access scope, cleanup, and error handling;
- Nextcloud API permission checks and least-privilege behavior;
- share password/expiration/permission defaults and disclosure;
- secret-safe logs and local metadata file permissions;
- idempotent connect/disconnect and complete uninstall behavior;
- compatibility with Dolphin/KIO service-menu conventions across supported Plasma versions.

Do not automatically install or enable service menus, perform API writes, create shares, or connect accounts as part of a build. Package staging and static tests must remain offline.

## Form-factor qualification

Start with Plasma Desktop and Dolphin/KIO. Bigscreen, Mobile, and Nano require independent UI, API, packaging, and accessibility qualification. A desktop service menu or System Settings KCM must not be marked supported on another form factor by inference.

## Next implementation stages

1. Refresh immutable source pins and generate a file-level divergence report.
2. Add offline manifest/schema validation and tests for duplicate IDs, invalid refs, unpinned release inputs, secret-bearing metadata, and unsafe synchronization policies.
3. Map a small, reviewed Craft dependency slice to KPort packages and compare reproducible build plans before enabling any package build.
4. Complete a static security and compatibility audit of KDE-Nextcloud-Services.
5. Qualify KDE Online Accounts provider/consumer support and hand capability metadata to BDFS AAME.
6. Add CI evidence and SBOM/provenance before considering package activation.

No credentials, provider connections, remote Nextcloud mutations, upstream writes, or production activation are performed by this foundation.
