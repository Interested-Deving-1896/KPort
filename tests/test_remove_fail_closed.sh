#!/usr/bin/env bash
# Regression tests for fail-closed KPort package removal.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REMOVE_SCRIPT="${ROOT}/lib/kport/cmd/remove.sh"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

export KPORT_DB_INSTALLED="${TMP}/db"
export TEST_STATE="${TMP}/state"
export C_BOLD='' C_DIM='' C_RESET='' C_GREEN=''
mkdir -p "$KPORT_DB_INSTALLED" "$TEST_STATE"

kport_is_installed() { [[ -d "${KPORT_DB_INSTALLED}/$1" ]]; }
kport_db_read() { [[ "$2" == "version" ]] && echo "1.0" || echo "misc"; }
kport_db_remove() { touch "${TEST_STATE}/db-removed"; }
kport_world_remove() { touch "${TEST_STATE}/world-removed"; }
kport_rdep_get() { :; }
kport_rdep_remove() { :; }
kport_find_pacscript() { return 1; }
kport_warn() { :; }
kport_error() { :; }
kport_info() { :; }
kport_header() { :; }
kport_confirm() { return 0; }
sudo() {
  if [[ "${FAIL_SUDO:-0}" == "1" ]]; then return 1; fi
  command "$@"
}
export -f kport_is_installed kport_db_read kport_db_remove kport_world_remove
export -f kport_rdep_get kport_rdep_remove kport_find_pacscript
export -f kport_warn kport_error kport_info kport_header kport_confirm sudo

prepare_pkg() {
  rm -rf "$KPORT_DB_INSTALLED/testpkg" "$TEST_STATE"/*
  mkdir -p "$KPORT_DB_INSTALLED/testpkg"
  : > "$KPORT_DB_INSTALLED/testpkg/rdeps"
}

assert_no_db_removal() {
  [[ ! -e "$TEST_STATE/db-removed" && ! -e "$TEST_STATE/world-removed" ]] || {
    echo "package records were removed after a failed file cleanup" >&2
    exit 1
  }
}

# Missing manifest must preserve package and world records.
prepare_pkg
if bash "$REMOVE_SCRIPT" --no-ask testpkg; then
  echo "missing-manifest removal unexpectedly succeeded" >&2
  exit 1
fi
assert_no_db_removal

# Unsafe path must be rejected before any privileged deletion.
prepare_pkg
printf '%s\n' "/tmp/../etc/important.conf" > "$KPORT_DB_INSTALLED/testpkg/files"
if bash "$REMOVE_SCRIPT" --no-ask testpkg; then
  echo "unsafe-manifest removal unexpectedly succeeded" >&2
  exit 1
fi
assert_no_db_removal

# Failed file deletion must retain database/world records for recovery.
prepare_pkg
TARGET="${TMP}/owned-file"
: > "$TARGET"
printf '%s\n' "$TARGET" > "$KPORT_DB_INSTALLED/testpkg/files"
export FAIL_SUDO=1
if bash "$REMOVE_SCRIPT" --no-ask testpkg; then
  echo "failed file removal unexpectedly succeeded" >&2
  exit 1
fi
assert_no_db_removal
unset FAIL_SUDO

# A valid manifest and successful cleanup may remove the package records.
prepare_pkg
TARGET="${TMP}/owned-file"
: > "$TARGET"
printf '%s\n' "$TARGET" > "$KPORT_DB_INSTALLED/testpkg/files"
bash "$REMOVE_SCRIPT" --no-ask testpkg
[[ -e "$TEST_STATE/db-removed" && -e "$TEST_STATE/world-removed" ]]
[[ ! -e "$TARGET" ]]

echo "KPort remove fail-closed regression tests passed."
