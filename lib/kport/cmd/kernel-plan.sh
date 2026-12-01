#!/usr/bin/env bash
# kport kernel-plan PROFILE.json
# Emit a deterministic planning record. This command never builds or installs.
set -euo pipefail
if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then
  echo "Usage: kport kernel-plan PROFILE.json"
  echo "Validates a KPort kernel target profile and writes a plan-only JSON record to stdout."
  exit 0
fi
[[ $# -eq 1 ]] || { echo "Usage: kport kernel-plan PROFILE.json" >&2; exit 2; }
exec python3 "${KPORT_ROOT}/scripts/kernel-plan.py" "$1"
