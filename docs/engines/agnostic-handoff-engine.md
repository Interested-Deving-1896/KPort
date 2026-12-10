# KPort Agnostic HandOff Engine

## Purpose and dependency

KPort is the platform/hardware compatibility broker for AHE. The shared envelope is owned by UAAPI at `schemas/agnostic-handoff/v1/handoff.schema.json`; consumers pin the reviewed schema revision/digest until a versioned release is available.

## Implemented safe slice

`python3 scripts/agnostic_handoff_compat.py --envelope handoff.json --profile platform.json` compares the declared requirements against a caller-supplied local platform profile. It checks architecture, OS family, consumer version, kernel release, kernel ABI, firmware constraints, generic capabilities, and hardware capabilities.

Hardware capability checks require membership in `verified_hardware_capabilities`. A capability appearing only in `detected_hardware_capabilities` is insufficient and fails closed. Unknown version formats, absent profile values, and mismatches fail closed. The result is compatibility evidence only; it is not an authorization decision.

## Platform qualification

Kernel/module handoffs should preserve source commit, kernel release, architecture, config and symbol-version digests, module inventory, and distinct build, compile, load, functional, hardware, installation, and boot qualification states. Do not infer hardware support from package/driver presence.

## Safety and remaining work

The adapter is offline and read-only. It does not detect hardware itself, fetch artifacts, invoke package managers, sign/load modules, run DKMS, update initramfs/boot configuration, update firmware, or reconfigure hardware.

Remaining work: bind verified capability evidence to the existing KPort hardware-detection provenance, add trusted profile acquisition and expiry, connect the UAAPI transfer interface, and run disposable cross-system compatibility fixtures. No privileged operations are enabled by this engine slice.
