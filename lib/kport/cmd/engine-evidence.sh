#!/usr/bin/env bash
# Read-only inspection of a KPort four-engine evidence bundle.
# No package, provider, host, device, or runtime operation is performed.
set -euo pipefail

usage() {
  cat <<'USAGE'
Usage: kport engine-evidence <inspect|plan|verify> <evidence.json>
  inspect  Show target and the four engine evidence states.
  plan     Show evidence gaps and safe next validation steps.
  verify   Validate the versioned JSON Schema and fail closed on unverified engines.
This command is read-only. It never registers engines or builds/installs packages.
USAGE
}

[[ $# -ge 2 ]] || { usage >&2; exit 2; }
mode="$1"; evidence="$2"
case "$mode" in inspect|plan|verify) ;; *) usage >&2; exit 2 ;; esac
[[ -f "$evidence" ]] || { echo "Evidence file not found: $evidence" >&2; exit 2; }

KPORT_ROOT="${KPORT_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)}"
schema="${KPORT_KIT_ENGINE_SCHEMA:-${KPORT_ROOT}/contracts/kit-engines/v1/kport-evidence.schema.json}"
[[ -f "$schema" ]] || { echo "Schema unavailable: $schema (set KPORT_KIT_ENGINE_SCHEMA)" >&2; exit 2; }

python3 - "$mode" "$evidence" "$schema" <<'PY'
import json, sys
from pathlib import Path

mode, evidence_path, schema_path = sys.argv[1:]
try:
    import jsonschema
except ImportError:
    print("Missing dependency: python3-jsonschema is required; no fallback validation is performed.", file=sys.stderr)
    raise SystemExit(2)

try:
    bundle = json.loads(Path(evidence_path).read_text(encoding="utf-8"))
    schema = json.loads(Path(schema_path).read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    errors = sorted(jsonschema.Draft202012Validator(schema).iter_errors(bundle),
                    key=lambda e: list(map(str, e.absolute_path)))
except (OSError, json.JSONDecodeError, ValueError) as exc:
    print(f"Cannot read evidence/schema: {exc}", file=sys.stderr)
    raise SystemExit(2)

if errors:
    for error in errors:
        path = ".".join(map(str, error.absolute_path)) or "<root>"
        print(f"SCHEMA ERROR {path}: {error.message}", file=sys.stderr)
    raise SystemExit(1)

engines = bundle["engines"]
names = (
    ("software_sdk", "Agnostic Software Development Kit"),
    ("platform_sdk", "Agnostic Platform Development Kit"),
    ("software_runtime", "Agnostic Software Runtime Kit"),
    ("platform_runtime", "Agnostic Platform Runtime Kit"),
)
print(f"Bundle: {bundle['bundle_id']} (schema {bundle['schema_version']})")
target = bundle["target"]
print("Target: {os} {release} / {architecture} / {abi} / {libc_or_runtime}".format(**target))
if mode == "inspect":
    for key, label in names:
        item = engines[key]
        print(f"{label}: status={item['status']} match={item['target_match']} "
              f"contract={item['contract_version']} method={item['evidence_method']}")
    pkg = bundle["package"]
    print(f"Package: {pkg['name']} {pkg['version']} ({pkg['format']})")
    print("Claims: build={build_claim}, install={install_claim}, native-runtime={native_runtime_claim}".format(**pkg))
    raise SystemExit(0)

gaps = []
for key, label in names:
    item = engines[key]
    if item["status"] != "verified":
        gaps.append(f"{label}: status is {item['status']}, not verified")
    if item["target_match"] not in ("exact", "compatible"):
        gaps.append(f"{label}: target match is {item['target_match']}")
    if item["evidence_method"] in ("schema-fixture", "manual-inspection", "unknown"):
        gaps.append(f"{label}: evidence method {item['evidence_method']} is not an execution test")

pkg = bundle["package"]
for claim in ("build_claim", "install_claim", "native_runtime_claim"):
    if pkg[claim] != "passed":
        gaps.append(f"package {claim} is {pkg[claim]}")

if mode == "plan":
    if gaps:
        print("Evidence gaps (no actions executed):")
        for gap in gaps:
            print(f"- {gap}")
        print("Next: obtain provider-owned, target-matched test evidence; then rerun verify.")
        raise SystemExit(1)
    print("No policy gaps detected in this evidence bundle. This is not authorization to activate or mutate anything.")
    raise SystemExit(0)

if gaps:
    print("NOT VERIFIED (fail-closed):")
    for gap in gaps:
        print(f"- {gap}")
    raise SystemExit(1)
print("VERIFIED evidence policy: all four engines and package claims meet the local acceptance checks.")
print("This result is evidence validation only; it does not authorize provider activation or package installation.")
PY
