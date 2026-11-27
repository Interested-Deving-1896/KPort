#!/usr/bin/env bash
# Shared safe output helpers for KPort hardware detectors.

# Emit JSON string contents (without surrounding quotes).
kport_json_escape() {
  local input=${1-}
  local output=""
  local char code escaped
  local i

  for ((i = 0; i < ${#input}; i++)); do
    char=${input:i:1}
    case "$char" in
      '"') output+='\\"' ;;
      '\\') output+='\\\\' ;;
      $'\\b') output+='\\b' ;;
      $'\\f') output+='\\f' ;;
      $'\\n') output+='\\n' ;;
      $'\\r') output+='\\r' ;;
      $'\\t') output+='\\t' ;;
      *)
        printf -v code '%d' "'$char"
        if ((code < 32)); then
          printf -v escaped '\\u%04x' "$code"
          output+="$escaped"
        else
          output+="$char"
        fi
        ;;
    esac
  done
  printf '%s' "$output"
}
