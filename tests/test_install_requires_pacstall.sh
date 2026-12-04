#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/lib" "$tmp/empty"
cat > "$tmp/lib/resolve.sh" <<'STUB'
C_BOLD=""
C_RESET=""
C_DIM=""
C_GREEN=""
kport_die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
kport_info() { printf '%s\n' "$*"; }
kport_warn() { printf 'WARN: %s\n' "$*"; }
kport_error() { printf 'ERROR: %s\n' "$*" >&2; }
kport_header() { :; }
kport_kv() { :; }
kport_confirm() { echo CONFIRM_WAS_REACHED; return 0; }
kport_resolve() { printf '%s\n' sample-package; }
kport_find_pacscript() { printf '%s\n' "$TEST_PACSCRIPT"; }
kport_pacscript_var() {
  case "$2" in
    pkgver) printf '1.0\n' ;;
    KCATEGORY) printf 'app\n' ;;
    *) printf '\n' ;;
  esac
}
STUB
cat > "$tmp/sample.pacscript" <<'PAC'
pkgver=1.0
KCATEGORY=app
PAC

install_script="$repo_root/lib/kport/cmd/install.sh"
export KPORT_LIB="$tmp/lib"
export TEST_PACSCRIPT="$tmp/sample.pacscript"

# Without Pacstall, a normal install must fail before prompting or mutating.
set +e
output="$(PATH="$tmp/empty" /bin/bash "$install_script" sample-package 2>&1)"
status=$?
set -e
[[ "$status" -ne 0 ]] || { echo "expected normal install to fail without pacstall"; exit 1; }
[[ "$output" == *"Pacstall is required"* ]] || { echo "missing fail-closed diagnostic"; echo "$output"; exit 1; }
[[ "$output" != *"CONFIRM_WAS_REACHED"* ]] || { echo "confirmation reached before dependency guard"; exit 1; }

# Dry-run remains available without Pacstall and must not mutate anything.
output="$(PATH="$tmp/empty" /bin/bash "$install_script" --dry-run sample-package 2>&1)"
[[ "$output" == *"Dry run"* ]] || { echo "dry-run unexpectedly failed without pacstall"; echo "$output"; exit 1; }

# Guard against reintroducing the old implicit fallback diagnostic.
if grep -Fq 'pacstall not found — running build() directly' "$install_script"; then
  echo "implicit direct fallback was reintroduced"
  exit 1
fi

echo "install requires pacstall regression tests passed"
