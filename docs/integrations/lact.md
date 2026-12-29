# LACT optional GPU provider

## Identity and ownership

KPort tracks LACT as an optional GPU-only package/provider. BDFS AAHE owns host discovery and driver/runtime/firmware/system qualification; KPort owns package recipes, dependencies, target ABI/toolchain and package-artifact qualification; FSA coordinates shared provenance and admission. CPU, NPU and TPU remain independent and must continue working when LACT is absent.

- Fork: https://github.com/Interested-Deving-1896/LACT
- Upstream: https://github.com/ilya-zlobintsev/LACT
- Initial downstream fork pin: `8a04261e26d0fc3dc3960828d0d1c9d1d209a68e`
- Upstream `master` was one commit ahead on 2026-12-29: `3d608cbe70aa615bb5bf01610cee757ae90896c9` (`fix: instruction cache labeled as data (#1314)`). The fork had not yet incorporated it; this is an explicit divergence, not verified parity.
- License: MIT; retain attribution and license notices.
- Upstream API: https://github.com/ilya-zlobintsev/LACT/blob/master/docs/API.md

## Current status

The machine-readable `providers/lact/provider.json` is intentionally `metadata-only`. No distribution is marked supported, no package recipe is claimed, no dependency set has been verified, and no build/artifact exists yet. Do not infer that a recipe is ready from upstream installation instructions.

Before a distro recipe is added, verify its packaging backend, exact dependency names/versions, architecture coverage, package signing/provenance, install/uninstall behavior and service lifecycle. Add a reproducible, non-publishing build and artifact inspection test before promoting the metadata states.

## Runtime and privilege boundary

LACT's API exposes both read-only discovery/telemetry requests and state-changing fan, power, clock, profile and device lifecycle commands. KPort package metadata must not expose write controls or enable the daemon. Default installation is explicit opt-in, LACT remains excluded from default images, and the TCP listener remains disabled. BDFS's current adapter only normalizes captured read-only responses offline.

No automatic daemon activation, privileged device permissions, fan/power/clock/voltage changes, overclocking, undervolting, device reset/detach, firmware/module changes, package publication, image inclusion, deployment or mirror propagation is included.

## Evidence separation

A package build proves only that a package artifact was produced for a specified target. It does not prove that the daemon starts safely, a driver works, telemetry is available, GPU controls are supported, or a workload runs. Those claims require separate evidence owned by BDFS AAHE and the relevant hardware/runtime provider. Missing or stale evidence remains unknown.

## Next gates

1. Audit fork divergence against the upstream pin and retain MIT provenance.
2. Verify per-distribution dependencies and add package recipes only for verified backends.
3. Add build/install/uninstall artifact tests without publishing or enabling services.
4. Integrate BDFS AAHE GPU evidence by reference; do not duplicate discovery.
5. Require independent review before promoting package metadata or enabling any runtime path.
