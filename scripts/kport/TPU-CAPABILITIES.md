# KPort TPU capability evidence

KPort's TPU detector extends the existing CPU/GPU/NPU hardware capability model.
It recognizes evidence for two Google accelerator families:

- **Coral Edge TPU** — Apex device nodes, the Linux Apex sysfs class, Google PCI
  vendor ID 1ac1, and the libedgetpu runtime.
- **Google Cloud TPU** — libtpu runtime presence and explicit TPU environment
  declarations such as TPU_NAME, TPU_WORKER_ID, TPU_ZONE, and TPU_ACCELERATOR_TYPE.

## Usage

    python3 scripts/kport/kport-detect-tpu.py --json

For fixture testing, --root PATH inspects a supplied filesystem root. The
detector emits kport.tpu-capability/v1 JSON with stable, sorted evidence.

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
- Existing NPU detection remains intact; TPU is distinct from generic NPU or NVIDIA Tensor Core.
- Runtime libraries or environment variables never prove physical hardware, successful
  inference, package compatibility, or performance.

The detector deliberately reports no TOPS estimate. Model-specific performance
requires authoritative hardware/runtime evidence and benchmark results.

## Tests

    python3 -m unittest tests.test_tpu_capability_detection -v

Physical hardware validation, runtime execution, package build qualification,
BDFS driver integration, and FSA schema conformance remain follow-up work.
