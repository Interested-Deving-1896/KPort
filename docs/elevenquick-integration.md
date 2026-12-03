# Eleven Quick Settings integration

KPort registers [Eleven Quick Settings](https://github.com/Interested-Deving-1896/elevenquick) as an optional third-party KDE Plasma 6 applet. The source is pinned to the inspected repository revision and its upstream package metadata.

## Ownership

- **Eleven Quick Settings** owns the applet implementation, QML UI, Python helpers, shell actions, and upstream release lifecycle.
- **KPort** owns source admission, target/channel compatibility, package metadata, dependency policy, and eventual package delivery.
- **kde-neon-editions** owns edition selection and image-level inclusion policy.
- **FSA** may coordinate source revision updates and CI evidence; it does not imply permission to publish or install the applet.
- Plasma and the desktop session own runtime APIs and services. KPort must not replace Plasma's System Tray or Quick Settings internals.

## Current source facts

- Repository: `https://github.com/Interested-Deving-1896/elevenquick`
- Inspected revision: `22152151ebec4164774ff8ec6603d67f52b4c9ff`
- Upstream package ID: `com.github.flesheatingbug.elevenquick`
- Version: `1.5.0`
- Package structure: `Plasma/Applet`
- Minimum Plasma API: `6.0`
- License: `GPL-2.0-or-later`

The applet provides quick-setting tiles, Wi-Fi and Bluetooth controls, audio/brightness sliders, application shortcuts, configurable custom actions, and a D-Bus-based system-tray presentation. Some capabilities depend on host tools and hardware and intentionally hide when unavailable.

## Compatibility and security policy

- Treat it as a **Plasma 6 userspace applet**, not a Plasma shell replacement or a core Plasma package.
- Do not infer availability from a Plasma version alone. Qualify each host's installed tools, D-Bus services, NetworkManager, BlueZ, audio stack, and power-profile interfaces.
- Keep installation and update operations in the logged-in user's context. Never run the upstream installer, updater, custom tile commands, or applet helper scripts as root.
- Custom tile commands are user-configured code execution. They must remain opt-in and user-scoped; they are not safe defaults for an image.
- Preserve the upstream GPL-2.0-or-later license and attribution.
- Do not silently enable the applet in a default edition. It remains opt-in until its package artifact, checksum, package install/uninstall behavior, and Plasma session smoke test are qualified.

## Packaging gate

A KPort Pacscript is intentionally not published by this registration-only change. The repository currently exposes source and release automation, but this integration has not yet independently verified a distributable `.plasmoid` artifact and its SHA-256 digest at the pinned revision. KPort must not use a placeholder checksum or `SKIP` to bypass integrity verification.

Before creating a deliverable package, add:
1. A verified immutable source/artifact URL and SHA-256.
2. A package recipe that installs the applet without executing its updater.
3. A package-content and license audit.
4. Install, upgrade, uninstall, and clean-user Plasma 6 session tests.
5. Runtime qualification for optional host commands and service integrations.

See `config/plasma-addons.yml` for the machine-readable admission record.
