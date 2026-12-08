# KPort TPU capability evidence

KPort's TPU detector extends the existing CPU/GPU/NPU hardware capability model.
It recognizes evidence for two Google accelerator families:

- **Coral Edge TPU** — Apex device nodes, the Linux Apex sysfs class, Google PCI
  vendor ID 1ac1, and the libedgetpu runtime.
- **Google Cloud TPU** — libtpu runtime presence and explicit TPU environment
  declarations such as TPU_NAME, TPU_WORKER_ID, TPU_ZONE, and TPU_ACCELERATOR_TYPE.

## Usage

    python3 scripts/kport/kport-detect-tpu.py --json
    bash scripts/kport/kport-detect.sh --json
    bash scripts/kport/kport-detect.sh --dry-run

The standalone detector emits `kport.tpu-capability/v1` JSON with stable,
sorted evidence. The existing `kport detect --json` orchestrator includes that
object under the top-level `tpu` key. Generated `hardware.conf` also records
`TPU_STATE`, `TPU_EDGE_TPU_STATE`, `TPU_CLOUD_TPU_STATE`, and
`TPU_RUNTIME_FLAGS`. For fixture testing, `--root PATH` inspects a supplied
filesystem root.

## Evidence semantics

| State | Meaning |
|---|---|
| device_observed | A Coral-like device interface or Google PCI vendor ID was observed |
| runtime_present | Runtime library exists, but no device is proven |
| environment_declared | TPU-related environment variables exist; no device/runtime is proven |
| runtime_and_environment_present | Both Cloud TPU runtime and environment declarations exist |
| unknown | No supported evidence was found |

Every capability remains unvalidated. The detector does not open device handles,
load modules, run inference, query cloud APIs, provision resources, install
packages, or write host state. PCI vendor evidence is indicative, not conclusive
proof of an operational Edge TPU.

## Integration boundaries

- KPort owns package/toolchain/ABI constraints and package qualification.
- BDFS owns OS, kernel, driver and runtime integration/qualification.
- FSA owns shared provider-neutral contracts, provenance and cross-project orchestration.
- Existing CPU/GPU/NPU detection remains intact; TPU evidence is surfaced separately and is not folded into NPU tiers or USE-flag derivation.
- TPU evidence does not automatically enable a TPU USE flag; package/build activation awaits explicit runtime and compatibility qualification.
- Runtime libraries or environment variables never prove physical hardware, successful
  inference, package compatibility, or performance.

## Framework/package inventory

The JSON report also includes a sorted `framework_inventory` based on installed
Python distribution metadata for JAX, jaxlib, TensorFlow, PyTorch, PyTorch/XLA,
TFLite Runtime, and PyCoral when present. This inventory does not import or
execute those packages. It records package/version presence only; it does not
assert that versions are mutually compatible, that a TPU backend is available,
or that inference works. KPort package/toolchain qualification must compare the
reported versions against an explicit, maintained compatibility matrix before
any build flag or package dependency is selected.

The detector deliberately reports no TOPS estimate. Model-specific performance
requires authoritative hardware/runtime evidence and benchmark results.

## Tests

    python3 -m unittest tests.test_tpu_capability_detection -v

The CI workflow runs detector fixtures, orchestrator-contract checks, Bash syntax
validation, standalone JSON validation, and an integrated `kport detect --json`
smoke test. These validate software behavior on a GitHub-hosted runner only.

Physical hardware validation, TPU runtime execution and version compatibility,
package build qualification, BDFS driver integration, and FSA schema conformance
remain follow-up work.
