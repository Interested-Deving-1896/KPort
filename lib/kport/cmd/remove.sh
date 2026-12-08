#!/usr/bin/env bash
# kport remove
#
# Uninstalls one or more packages and removes them from the database.
#
# Usage: kport remove [options] <pkgname...>
#
# Options:
#   --ask       Confirm before removing (default)
#   --no-ask    Remove without confirmation
#   --dry-run   Show what would be removed without doing it
#   --force     Skip reverse-dep safety check
#   --help

set -uo pipefail

# ── Parse args ────────────────────────────────────────────────────────────────

ASK=true
DRY_RUN=false
FORCE=false
PACKAGES=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --ask)     ASK=true;     shift ;;
    --no-ask)  ASK=false;    shift ;;
    --dry-run) DRY_RUN=true; shift ;;
    --force)   FORCE=true;   shift ;;
    --help|-h)
      sed -n '2,/^$/p' "${BASH_SOURCE[0]}" | grep '^#' | sed 's/^# \?//'
      exit 0 ;;
    -*) kport_die "Unknown option: $1" ;;
    *)  PACKAGES+=("$1"); shift ;;
  esac
done

[[ ${#PACKAGES[@]} -eq 0 ]] && kport_die "Usage: kport remove <pkgname...>"

# ── Verify packages are installed ─────────────────────────────────────────────

to_remove=()
for pkg in "${PACKAGES[@]}"; do
  if ! kport_is_installed "$pkg"; then
    kport_warn "${pkg} is not installed — skipping"
    continue
  fi
  to_remove+=("$pkg")
done

[[ ${#to_remove[@]} -eq 0 ]] && { kport_info "Nothing to remove."; exit 0; }

# ── Reverse-dep check ─────────────────────────────────────────────────────────
# Warn if any installed package depends on a package being removed.
# Uses the rdeps index built at install time (O(1) per package).
# Falls back to a full scan if the index is absent (pre-index installs).
# Skipped with --force.

rdep_warnings=0
[[ "$FORCE" == "true" ]] && rdep_warnings=-1  # sentinel: skip check
for pkg in "${to_remove[@]}"; do
  [[ "$rdep_warnings" -eq -1 ]] && break   # --force: skip
  rdeps=()

  # Fast path: rdeps index
  while IFS= read -r rdep; do
    [[ -z "$rdep" ]] && continue
    # Skip packages also being removed
    local_skip=false
    for r in "${to_remove[@]}"; do
      [[ "$r" == "$rdep" ]] && local_skip=true && break
    done
    [[ "$local_skip" == "true" ]] && continue
    kport_is_installed "$rdep" && rdeps+=("$rdep")
  done < <(kport_rdep_get "$pkg")

  # Slow fallback: full scan for packages installed before rdep index existed
  if [[ ${#rdeps[@]} -eq 0 && ! -f "${KPORT_DB_INSTALLED}/${pkg}/rdeps" ]]; then
    while IFS= read -r -d '' installed_dir; do
      installed_pkg=$(basename "$installed_dir")
      local_skip=false
      for r in "${to_remove[@]}"; do
        [[ "$r" == "$installed_pkg" ]] && local_skip=true && break
      done
      [[ "$local_skip" == "true" ]] && continue
      pacscript=$(kport_find_pacscript "$installed_pkg" 2>/dev/null) || continue
      if kport_pacscript_array "$pacscript" depends 2>/dev/null | grep -qxF "$pkg"; then
        rdeps+=("$installed_pkg")
      fi
    done < <(find "$KPORT_DB_INSTALLED" -mindepth 1 -maxdepth 1 -type d -print0 2>/dev/null)
  fi

  if [[ ${#rdeps[@]} -gt 0 ]]; then
    kport_warn "${pkg} is required by: ${rdeps[*]}"
    (( rdep_warnings++ )) || true
  fi
done

if [[ "$rdep_warnings" -gt 0 ]]; then
  kport_warn "Removing these packages may break installed packages."
  if [[ "$ASK" == "true" ]]; then
    kport_confirm "Remove anyway?" || { kport_info "Aborted."; exit 0; }
  fi
fi

# ── Show plan ─────────────────────────────────────────────────────────────────

kport_header "Remove plan (${#to_remove[@]} package(s))"
for pkg in "${to_remove[@]}"; do
  ver=$(kport_db_read "$pkg" version)
  category=$(kport_db_read "$pkg" category)
  printf "  ${C_BOLD}%-30s${C_RESET} ${C_DIM}%-12s  %s${C_RESET}\n" \
    "$pkg" "$ver" "$category"
done
echo ""

if [[ "$DRY_RUN" == "true" ]]; then
  kport_info "Dry run — nothing will be removed."
  exit 0
fi

if [[ "$ASK" == "true" ]]; then
  kport_confirm "Remove these packages?" || { kport_info "Aborted."; exit 0; }
fi

# ── Remove each package ───────────────────────────────────────────────────────

ok=0; failed=0

for pkg in "${to_remove[@]}"; do
  kport_header "Removing ${pkg}"

  category=$(kport_db_read "$pkg" category)

  # Fail closed unless a non-empty, structurally safe installed-file manifest exists.
  # Never discard package records when file ownership cannot be established.
  files_list="${KPORT_DB_INSTALLED}/${pkg}/files"
  if [[ ! -s "$files_list" ]]; then
    kport_error "Missing or empty installed-file manifest for ${pkg} — refusing removal"
    (( failed++ )) || true
    continue
  fi

  # Validate the complete manifest before deleting anything. Entries are
  # newline-delimited by the current installer, so reject unsafe paths and
  # directories/special files rather than attempting privileged deletion.
  remove_failed=0
  manifest_entries=0
  while IFS= read -r f || [[ -n "$f" ]]; do
    [[ -z "$f" ]] && continue
    (( manifest_entries++ )) || true
    if [[ "$f" != /* || "$f" == "/" || "$f" == *"/../"* || "$f" == */.. ]]; then
      kport_error "Unsafe path in installed-file manifest for ${pkg}: $f"
      remove_failed=1
      continue
    fi
    if [[ -e "$f" || -L "$f" ]]; then
      if [[ ! -f "$f" && ! -L "$f" ]]; then
        kport_error "Manifest entry is not a regular file or symlink for ${pkg}: $f"
        remove_failed=1
      fi
    fi
  done < "$files_list"

  if [[ "$manifest_entries" -eq 0 || "$remove_failed" -eq 1 ]]; then
    kport_error "Installed-file manifest validation failed for ${pkg} — refusing removal"
    (( failed++ )) || true
    continue
  fi

  kport_info "Removing ${manifest_entries} files..."
  while IFS= read -r f || [[ -n "$f" ]]; do
    [[ -z "$f" ]] && continue
    if [[ -f "$f" || -L "$f" ]]; then
      sudo rm -f -- "$f" || {
        kport_error "Could not remove: $f"
        remove_failed=1
      }
    fi
  done < "$files_list"

  if [[ "$remove_failed" -eq 1 ]]; then
    kport_error "File removal was incomplete for ${pkg}; retaining package database and world records for recovery"
    (( failed++ )) || true
    continue
  fi

  # Remove empty directories only after all file removals succeeded.
  while IFS= read -r f || [[ -n "$f" ]]; do
    [[ -z "$f" ]] && continue
    dir=$(dirname "$f")
    [[ -d "$dir" ]] && sudo rmdir --ignore-fail-on-non-empty -- "$dir" 2>/dev/null || true
  done < "$files_list"

  # Remove this package from its deps' rdeps index
  pacscript_for_rdep=$(kport_find_pacscript "$pkg" 2>/dev/null) || true
  [[ -n "$pacscript_for_rdep" ]] && kport_rdep_remove "$pkg" "$pacscript_for_rdep"

  # Remove from database
  kport_db_remove "$pkg"
  kport_world_remove "$pkg" "$category"

  kport_info "${C_GREEN}✔${C_RESET} Removed ${pkg}"
  (( ok++ )) || true
  echo ""
done

echo ""
kport_info "Remove complete — succeeded: ${ok}  failed: ${failed}"
[[ "$failed" -gt 0 ]] && exit 1 || exit 0
