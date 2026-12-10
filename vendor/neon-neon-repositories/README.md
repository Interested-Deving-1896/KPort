# Vendored KDE Neon repository package source

This directory is an inert, provenance-pinned source snapshot of KDE's neon-neon-repositories project.

- Canonical project: https://invent.kde.org/neon/neon/repositories
- Public GitHub mirror: https://github.com/KDE/neon-neon-repositories
- Source branch: Neon/unstable
- Source commit: 0324e725ec4cab8469a435d00b183dd8d448056a
- Snapshot scope: source files listed by the upstream tree at that revision; see the manifest below.

## Import policy

The files are retained as source evidence and are not executed by KPort. In particular, Debian maintainer scripts and debian/rules are untrusted package lifecycle/build inputs. They must not be sourced or run by the repository catalog validator, Discover adapter, metadata indexer, or any ordinary KPort read-only operation. No APT source files are written, no signing keys installed, and no apt-get update invoked by this snapshot.

The upstream .reuse/dep5 entry is a symlink (mode 120000) to ../debian/copyright. Its target text was materialized here as a regular file so the REUSE metadata remains inspectable; this intentionally does not preserve the upstream symlink mode. The original symlink blob and target are recorded separately in SOURCE-MANIFEST.json.

The GitHub contents import preserves file text, not every upstream Git mode. The upstream debian/rules file is executable in the source tree; this vendored copy is inert and must not be treated as a runnable build recipe. Use the pinned upstream Git object when a byte- and mode-faithful source archive is required.

## Licensing

The upstream Debian copyright file declares the Debian packaging under the alternatives GPL-2.0-only OR GPL-3.0-only OR LicenseRef-KDE-Accepted-GPL. The corresponding license texts are included under LICENSES/. The two signing-key asset sidecars declare CC0-1.0; those sidecars are included next to their respective .asc files. Preserve these records when redistributing or transforming the snapshot.

## Imported upstream paths

- LICENSES/FSFAP.txt
- LICENSES/GPL-2.0-only.txt
- LICENSES/GPL-3.0-only.txt
- LICENSES/LicenseRef-KDE-Accepted-GPL.txt
- dbgsym-release-key.asc and .license
- debian/changelog
- debian/control
- debian/copyright
- debian/neon-repositories-mozilla-firefox.install
- debian/neon-repositories-mozilla-firefox.postinst
- debian/neon-repositories-mozilla-firefox.postrm
- debian/neon-repositories-ubuntu-ddebs.install
- debian/neon-repositories-ubuntu-ddebs.postinst
- debian/neon-repositories-ubuntu-ddebs.postrm
- debian/rules
- debian/source/format
- debian/source/options
- org-kde-neon-packages-mozilla-org-pin
- org.kde.neon.com.ubuntu.ddebs.metainfo.xml
- org.kde.neon.packages.mozilla.org.asc and .license
- org.kde.neon.packages.mozilla.org.metainfo.xml

The two AppStream metainfo files include the Japanese localized additions present at the pinned September 2026 upstream commit. The OpenOS GitLab mirror was one commit behind at the time of the recorded mirror audit; the GitHub user fork matched the KDE GitHub commit exactly.
