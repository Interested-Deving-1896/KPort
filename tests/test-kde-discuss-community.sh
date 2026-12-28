#!/usr/bin/env bash
# Offline smoke tests for kport community URL generation.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CMD="${ROOT}/lib/kport/cmd/community.sh"

bash -n "${ROOT}/bin/kport" "$CMD"

assert_eq() {
  local expected="$1" actual="$2"
  if [[ "$actual" != "$expected" ]]; then
    printf 'FAIL: expected <%s>, got <%s>\n' "$expected" "$actual" >&2
    exit 1
  fi
}

assert_eq "https://discuss.kde.org/" "$(bash "$CMD")"
assert_eq "https://discuss.kde.org/categories" "$(bash "$CMD" --categories)"
assert_eq "https://discuss.kde.org/search?q=plasma+wayland" "$(bash "$CMD" --search "plasma wayland")"
assert_eq "https://discuss.kde.org/search?q=KDE+%26+Qt" "$(bash "$CMD" "KDE & Qt")"

if bash "$CMD" --categories --search plasma >/dev/null 2>&1; then
  echo "FAIL: conflicting modes should be rejected" >&2
  exit 1
fi
if bash "$CMD" --unknown >/dev/null 2>&1; then
  echo "FAIL: unknown options should be rejected" >&2
  exit 1
fi

echo "KDE Discuss community command tests passed."
