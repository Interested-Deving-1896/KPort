#!/usr/bin/env python3
"""Read-only discovery of Google Cloud TPU and Coral Edge TPU evidence."""
from __future__ import annotations
import argparse
import json
import os
import importlib.metadata
from pathlib import Path
from typing import Mapping

SCHEMA_VERSION = "kport.tpu-capability/v1"
CLOUD_ENV_KEYS = ("TPU_NAME", "TPU_WORKER_ID", "TPU_ZONE", "TPU_ACCELERATOR_TYPE")

def _library_present(root: Path, names: tuple[str, ...]) -> bool:
    for directory in (root / "usr/lib", root / "usr/lib64", root / "lib",
                      root / "lib64", root / "usr/local/lib"):
        if not directory.is_dir():
            continue
        try:
            for entry in directory.iterdir():
                if any(entry.name == name or entry.name.startswith(name + ".") for name in names):
                    return True
        except OSError:
            continue
    return False

def _edge_device_present(root: Path) -> tuple[bool, list[str]]:
    evidence: list[str] = []
    dev = root / "dev"
    if dev.is_dir():
        try:
            evidence.extend(f"/dev/{entry.name}" for entry in dev.glob("apex_*"))
        except OSError:
            pass
    pci_root = root / "sys/bus/pci/devices"
    if pci_root.is_dir():
        try:
            for device in pci_root.iterdir():
                try:
                    if (device / "vendor").read_text(encoding="ascii").strip().lower() == "0x1ac1":
                        evidence.append(f"/sys/bus/pci/devices/{device.name}/vendor=0x1ac1")
                except OSError:
                    continue
        except OSError:
            pass
    apex_class = root / "sys/class/apex"
    if apex_class.is_dir():
        try:
            evidence.extend(f"/sys/class/apex/{device.name}" for device in apex_class.iterdir())
        except OSError:
            pass
    return bool(evidence), sorted(set(evidence))

def _framework_inventory() -> list[dict[str, str]]:
    """Report installed distribution metadata without importing ML frameworks."""
    package_map = {
        "jax": "jax", "jaxlib": "jaxlib", "tensorflow": "tensorflow",
        "torch": "pytorch", "torch-xla": "pytorch-xla",
        "tflite-runtime": "tflite-runtime", "pycoral": "pycoral",
    }
    found = []
    for distribution, family in package_map.items():
        try:
            version = importlib.metadata.version(distribution)
        except importlib.metadata.PackageNotFoundError:
            continue
        found.append({"distribution": distribution, "family": family, "version": version})
    return sorted(found, key=lambda item: item["distribution"])

def detect(root: Path = Path("/"), environ: Mapping[str, str] | None = None) -> dict:
    env = os.environ if environ is None else environ
    edge_runtime = _library_present(root, ("libedgetpu.so",))
    cloud_runtime = _library_present(root, ("libtpu.so",))
    edge_device, edge_evidence = _edge_device_present(root)
    cloud_env = sorted(key for key in CLOUD_ENV_KEYS if env.get(key))
    capabilities = []
    if edge_device or edge_runtime:
        capabilities.append({
            "provider": "google", "family": "coral-edge-tpu",
            "state": "device_observed" if edge_device else "runtime_present",
            "runtime_present": edge_runtime, "device_observed": edge_device,
            "evidence": edge_evidence + (["libedgetpu"] if edge_runtime else []),
            "qualification": "unvalidated",
        })
    if cloud_runtime or cloud_env:
        state = ("runtime_and_environment_present" if cloud_runtime and cloud_env
                 else "runtime_present" if cloud_runtime else "environment_declared")
        capabilities.append({
            "provider": "google", "family": "cloud-tpu", "state": state,
            "runtime_present": cloud_runtime, "environment_keys": cloud_env,
            "device_observed": False,
            "evidence": (["libtpu"] if cloud_runtime else []) + cloud_env,
            "qualification": "unvalidated",
        })
    capabilities.sort(key=lambda item: item["family"])
    return {
        "schema_version": SCHEMA_VERSION, "detector": "kport-detect-tpu",
        "read_only": True,
        "overall_state": "evidence_found" if capabilities else "unknown",
        "capabilities": capabilities,
        "framework_inventory": _framework_inventory(),
        "framework_inventory_semantics": "installed distribution metadata only; packages are not imported or executed",
        "limitations": [
            "Library presence and environment declarations do not prove a usable TPU.",
            "No driver, runtime, device handle, workload, cloud API, or performance probe is executed.",
            "Hardware, runtime, package-build, and workload qualification are separate states.",
        ],
    }

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("/"),
                        help="filesystem root for offline inspection and tests")
    parser.add_argument("--json", action="store_true", help="emit deterministic JSON")
    args = parser.parse_args()
    print(json.dumps(detect(args.root), indent=2, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
