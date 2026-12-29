#!/usr/bin/env bash
# Offline integration tests for package-context KDE Discuss discovery.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

mkdir -p "$TMP/packages/utilities" "$TMP/home"
cat > "$TMP/packages/utilities/sample-tool.pacscript" <<'PAC'
pkgname=sample-tool
pkgver=1.0
pkgdesc="A sample utility"
url="https://example.invalid/"
KCATEGORY=utilities
PAC

output="$(
  KPORT_ROOT="$TMP" \
  KPORT_LIB_DIR="$ROOT/lib/kport" \
  HOME="$TMP/home" \
  bash "$ROOT/bin/kport" info sample-tool
)"

expected='https://discuss.kde.org/search?q=sample-tool+utilities'
if ! grep -Fq "$expected" <<<"$output"; then
  printf 'FAIL: package info did not include contextual community URL\n' >&2
  printf '%s\n' "$output" >&2
  exit 1
fi

echo "KDE Discuss package-context tests passed."
