# Merkuro package integration

## Upstream signal and release

Carl Schwan's 2026-12-27 post, [Merkuro: Testing welcome](https://carlschwan.eu/2026/12/27/merkuro-testing-welcome/), asks users to test the recently improved Merkuro suite and report regressions or missing features. Treat that post as a testing-priority signal. Canonical source and release identity remain with KDE:

- KDE Invent project: https://invent.kde.org/pim/merkuro
- Application page: https://apps.kde.org/merkuro/
- KDE Gear 26.12.0 source: https://download.kde.org/stable/release-service/26.12.0/src/merkuro-26.12.0.tar.xz
- Detached signature: https://download.kde.org/stable/release-service/26.12.0/src/merkuro-26.12.0.tar.xz.sig

The KDE release directory lists the 26.12.0 archive and detached signature. The archive SHA-256 and detached signature have **not** been independently verified in this repository; do not create a source-build recipe using a guessed checksum.

## Verified Neon package availability

The KDE Neon release AppStream report for Ubuntu Noble was checked on 2026-12-27. It lists the native binary package **merkuro**, version **26.12.0-0zneon+24.04+noble+release+build65**, for **amd64**, with Calendar, Contacts and Mail AppStream IDs and all three desktop launchers. It also lists the binaries merkuro-calendar, merkuro-contact and merkuro-mail.

Evidence: https://metadata.neon.kde.org/appstream/release_noble/html/noble/main/metainfo/merkuro.html

This changes the integration path: **KPort should consume and describe the existing Neon-native package, not create a duplicate Pacscript for the same Neon package.** No custom source build or BDFS artifact is justified while the target repository already supplies the binary. The evidence establishes AppStream publication in Neon release/Noble/amd64; it does not establish availability in every Neon channel, base release, architecture, or a local user's configured APT view.

Important metadata discrepancy: the current AppStream record identifies Mail as part of the stable 26.12.0 package, but some Mail descriptive translations still contain older beta/read-only wording. The upstream blog describes a more capable Mail release. Treat Mail feature claims as unqualified until the packaged application is exercised and the metadata discrepancy is resolved.

## KPort responsibility

KPort owns package identity, dependency mapping, catalog projection and qualification evidence. BDFS remains responsible for qualified build environments and verified artifacts when KPort actually needs to build a source package; FSA remains responsible for cross-repository source provenance and orchestration. KPort must not duplicate the Neon userspace/rootfs builder or build a second copy of a package already provided by Neon.

The 26.12.0 suite comprises three user-facing applications:

- **Mail:** reply/reply-all/forward, scheduled and queued sending, threading, signatures, encryption/decryption and invitation handling (runtime qualification outstanding).
- **Calendar:** invitation sending, attendee completion from contacts, organizer selection, time-zone and event behavior.
- **Contacts:** vCard import/export, address-book operations and sharing integrations.

The upstream project uses Akonadi and KDE PIM runtime components. A complete dependency closure still needs to be extracted from the exact Neon binary package metadata and checked against the intended edition/release. AppStream presence alone is not a dependency-closure proof.

## Candidate record

The machine-readable candidate record at config/package-candidates/merkuro-26.12.0.json records the verified Neon release/Noble/amd64 package observation and its AppStream evidence. It remains a KPort integration candidate: KPort has not registered it in its own catalog, has not run install/remove/upgrade tests, and has not independently built or qualified the package.

## Admission and qualification gates

1. Preserve the Neon package as the preferred source for KDE Neon; do not create a duplicate Pacscript unless a distinct, justified non-Neon target requires one.
2. Extract the exact merkuro binary package control metadata and resolve all Depends/Pre-Depends/Recommends against the target Neon release; record package versions and architecture.
3. Verify AppStream component IDs, desktop entries, binary names and package contents against the downloaded Neon package metadata.
4. Reconcile the stale Mail beta/read-only descriptive strings with the actual 26.12.0 upstream documentation and runtime behavior.
5. Test install, remove and upgrade in a disposable Noble-based Neon VM without replacing Kontact/KMail/KOrganizer/KAddressBook.
6. Test Mail only against controlled IMAP/SMTP services; use synthetic calendars and contacts. Test signatures, encryption/decryption, invitations, vCard round trips, time zones, accessibility and Akonadi restart/recovery.
7. Register the package in KPort's catalog only after the metadata and qualification gates pass. Do not publish a new package or repository artifact without separate release authorization.

No APT source, key, package transaction, Discover catalog entry, publication, signing, mirror propagation, release or deployment is activated by this PR.
