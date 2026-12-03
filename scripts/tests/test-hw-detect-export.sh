#!/usr/bin/env bash
# Regression tests for the KPort shell-export contract.
# Run with: bash scripts/tests/test-hw-detect-export.sh

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR"

# Detector --export stdout must contain only shell export assignments.
detector_output="$(bash scripts/kport/kport-detect.sh --export 2>/dev/null)"
if grep -q '^\[kport detect\]' <<<"$detector_output"; then
  echo "Detector diagnostics leaked into --export stdout." >&2
  exit 1
fi
if grep -Ev '^export [A-Z0-9_]+=' <<<"$detector_output" | grep -q .; then
  echo "Detector --export emitted a non-assignment line." >&2
  exit 1
fi
eval "$detector_output"
: "${CPU_ARCH:?CPU_ARCH missing from detector exports}"
: "${CPU_TIER:?CPU_TIER missing from detector exports}"
: "${GPU_TIER:?GPU_TIER missing from detector exports}"
: "${NPU_TIER:?NPU_TIER missing from detector exports}"

# Combined options must select the requested cross target and preserve exports.
build_output="$(bash scripts/kport/kport-build-flags.sh --export --cross arm64 2>/dev/null)"
eval "$build_output"
[[ "${KPORT_ARCH:-}" == "arm64" ]]
[[ "${KPORT_CROSS:-}" == "true" ]]
[[ "${KPORT_CROSS_TRIPLE:-}" == "aarch64-linux-gnu" ]]
[[ "${KPORT_CFLAGS:-}" == *"-march=armv8-a"* ]]

# JSON mode must expose the same cross-target contract.
json_output="$(bash scripts/kport/kport-build-flags.sh --json --cross arm64 2>/dev/null)"
python3 -c '
import json, sys
data = json.load(sys.stdin)
assert data["KPORT_ARCH"] == "arm64", data
assert data["KPORT_CROSS"] == "true", data
assert data["KPORT_CROSS_TRIPLE"] == "aarch64-linux-gnu", data
assert data["KPORT_MAKE_ARGS"], data
' <<<"$json_output"

echo "KPort hardware detector/build-flags export contract: PASS"
