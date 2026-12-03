#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$ROOT/scripts/kport/kport-output.sh"

# A model string is external hardware metadata. Shell metacharacters and
# control characters must survive assignment export without being evaluated.
payload=$'model "quoted" \\ $(printf INJECTED)\nnext\tline'
printf -v assignment 'MODEL=%q' "$payload"
eval "$assignment"
[[ "$MODEL" == "$payload" ]]

escaped="$(kport_json_escape "$payload")"
python3 - "$escaped" "$payload" <<'PY'
import json
import sys

decoded = json.loads('"' + sys.argv[1] + '"')
assert decoded == sys.argv[2], "JSON escaping did not round-trip"
PY

# Every public detector mode and the orchestrator must emit valid JSON.
for detector in cpu gpu npu; do
  echo "Validating ${detector} detector JSON output"
  timeout 30s bash "$ROOT/scripts/kport/kport-detect-${detector}.sh" --json |
    python3 -c 'import json,sys; json.load(sys.stdin)'
done
echo "Validating orchestrator JSON output"
timeout 60s bash "$ROOT/scripts/kport/kport-detect.sh" --json |
  python3 -c 'import json,sys; json.load(sys.stdin)'
