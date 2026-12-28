# Merkuro package integration

## Upstream signal and release

Carl Schwan's 2026-12-27 post, [Merkuro: Testing welcome](https://carlschwan.eu/2026/12/27/merkuro-testing-welcome/), asks users to test the recently improved Merkuro suite and report regressions or missing features. Treat that post as a testing-priority signal. Canonical source and release identity remain with KDE:

- KDE Invent project: https://invent.kde.org/pim/merkuro
- Application page: https://apps.kde.org/merkuro/
- KDE Gear 26.12.0 source: https://download.kde.org/stable/release-service/26.12.0/src/merkuro-26.12.0.tar.xz
- Detached signature: https://download.kde.org/stable/release-service/26.12.0/src/merkuro-26.12.0.tar.xz.sig

KDE's release directory lists the 26.12.0 source archive and detached signature. The archive SHA-256 and signature verification have not yet been independently established in this repository. Do not create a Pacscript with a guessed checksum.

## KPort responsibility

KPort should own the eventual package identity, recipe, target package dependency mapping, package build/test evidence, and AppStream/catalog projection. BDFS remains responsible for qualified build environments and verified artifacts; FSA remains responsible for cross-repository source provenance and orchestration. KPort must not duplicate the Neon userspace/rootfs builder.

The 26.12.0 suite comprises three user-facing applications:

- Mail: reply/reply-all/forward, scheduled and queued sending, optional threading, signatures, encryption/decryption, and invitation handling.
- Calendar: invitation sending, attendee completion from contacts, organizer selection, time-zone and event behavior.
- Contacts: vCard import/export, address-book operations, and sharing integrations.

The upstream project uses Akonadi and KDE PIM runtime components. The README explicitly recommends a current KDE Frameworks/KDE PIM stack and `kdepim-runtime`; therefore a package recipe must resolve the complete target dependency closure, not merely compile the Merkuro source package.

## Candidate record

`config/package-candidates/merkuro-26.12.0.json` is a deliberately non-installable package candidate. It records source URLs, app IDs, release identity, and explicit unresolved states. It is not a Pacscript, package index entry, repository publication, or Discover transaction.

## Package recipe admission gates

Do not add `packages/gear/merkuro/merkuro.pacscript` until all of these are complete:

1. Fetch the exact KDE 26.12.0 source archive and independently compute SHA-256.
2. Verify the detached signature against a KDE release key whose fingerprint is independently established; record key provenance and verification evidence.
3. Inspect the source's CMake dependency declarations and current KDE packaging metadata.
4. Map every build/runtime dependency to actual packages in the intended KDE Neon/Ubuntu base. Do not copy Arch package names into a Debian/Neon recipe.
5. Determine whether the binary package set is one suite package or split libraries/plugins; preserve the three application desktop entries and AppStream components.
6. Check the exact target architecture and release. Current KPort Qt 6 package conventions do not imply i386 support.
7. Build in a disposable, unprivileged, pinned BDFS environment; capture source, toolchain, dependency, build, SBOM/license, and artifact evidence.
8. Run install/remove/upgrade tests in a disposable Neon VM and test the three applications against controlled services.
9. Publish no repository metadata or packages until the separate release and authorization gates pass.

Do not infer that `kalendar` should be replaced or removed until target distribution package metadata and upgrade behavior prove the transition safe. Merkuro and Kontact/KMail/KOrganizer are intended to coexist; this integration must not silently remove the established suite.

## Test plan

Use disposable IMAP/SMTP accounts, synthetic calendars, and synthetic address books. Test Mail sending and scheduling only against controlled endpoints. Test invitation workflows, signatures, encryption/decryption, threading, vCard round trips, accessibility, time zones, recurring events, Akonadi restart/recovery, and upgrade/removal. Never place personal mail, contact data, credentials, or real account tokens in fixtures or CI.

Report defects to KDE Bugzilla with minimal synthetic reproductions. A feature listed in an announcement is not itself proof of successful operation on a target Neon release.
