# Alien adapter safety contract

Alien is an optional **archive-format interoperability** tool, not a KPort package builder, dependency solver, ABI translator, package-manager bridge, or operating-system migration engine.

## Permitted use

- Inspect a package archive and produce a conversion report before conversion.
- Convert a narrowly allowlisted, non-essential application archive only when no practical target-native rebuild exists.
- Keep converted output quarantined and uninstalled until target-native validation passes.

## Mandatory gates

1. Record source format, source package metadata, checksum, origin, licence and conversion-tool version.
2. Inspect architecture, ELF interpreter/ABI, linked libraries, dependency closure, file paths, ownership, permissions, symlinks, conffiles and maintainer scripts.
3. Reject unresolved dependencies, path collisions, unsafe links, unsupported architectures and scriptlets that cannot be reviewed.
4. Run conversion unprivileged in a disposable, network-disabled workspace by default; do not inherit host credentials or mounts.
5. Never execute converted maintainer scripts automatically. Never auto-install converted output.
6. Emit a machine-readable report and provenance record. Preserve original archive and conversion logs without secrets.

## Hard denylist

Never use Alien to convert or replace libc, init/systemd, kernel, bootloader, drivers, firmware, package managers, security modules, core networking, or other base-system/boot-critical packages. Never use it as a substitute for native KDE builds or cross-distribution rootfs conversion.

## Target-native preference

Prefer KDE upstream source + target-native recipe + target-native package. Alien is an exception path, not a supported-distribution qualification mechanism. A successful archive conversion does not qualify a distro, package, ABI or image.

## Current status

This document defines a safety contract only. It does not claim an Alien implementation, repository audit, runtime sandbox, or passing conversion tests. The supplied `Interested-Deving-1896/alien` source remains unaudited until its source tree, licence, upstream ancestry and tests are reviewed.
