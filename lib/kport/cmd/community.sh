#!/usr/bin/env bash
# kport community — open or print a KDE Discuss community discovery link.
#
# Usage:
#   kport community [--search QUERY] [--open]
#   kport community --categories
#
# This command is deliberately link-first and read-only. It does not fetch,
# scrape, authenticate to, or write to KDE Discuss.
set -euo pipefail

BASE_URL="https://discuss.kde.org"
SEARCH=""
OPEN=false
CATEGORIES=false

usage() {
  cat <<'USAGE'
Usage: kport community [options] [query...]

Open or print a KDE Discuss community discovery link.

Options:
  --search QUERY   Search KDE Discuss for QUERY
  --categories    Print the live KDE Discuss category index URL
  --open           Open the resulting HTTPS URL with xdg-open
  --help, -h       Show this help

Without a query, prints the KDE Discuss home page URL. Search results and
category destinations remain hosted by KDE Discuss. No forum account,
credential, API key, or write operation is used.
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --search)
      [[ $# -ge 2 && -n "$2" ]] || { echo "community: --search requires a query" >&2; exit 2; }
      SEARCH="$2"; shift 2 ;;
    --categories)
      CATEGORIES=true; shift ;;
    --open)
      OPEN=true; shift ;;
    --help|-h)
      usage; exit 0 ;;
    --)
      shift
      SEARCH="${SEARCH:+${SEARCH} }$*"
      break ;;
    -*)
      echo "community: unknown option: $1" >&2
      usage >&2
      exit 2 ;;
    *)
      SEARCH="${SEARCH:+${SEARCH} }$1"; shift ;;
  esac
done

if [[ "$CATEGORIES" == "true" && -n "$SEARCH" ]]; then
  echo "community: choose either --categories or a search query, not both" >&2
  exit 2
fi

if [[ "$CATEGORIES" == "true" ]]; then
  URL="${BASE_URL}/categories"
elif [[ -n "$SEARCH" ]]; then
  ENCODED_QUERY="$(python3 -c 'import sys, urllib.parse; print(urllib.parse.quote_plus(sys.argv[1]))' "$SEARCH")"
  URL="${BASE_URL}/search?q=${ENCODED_QUERY}"
else
  URL="$BASE_URL/"
fi

printf '%s\n' "$URL"

if [[ "$OPEN" == "true" ]]; then
  if ! command -v xdg-open >/dev/null 2>&1; then
    echo "community: xdg-open is unavailable; copy the URL above into a browser" >&2
    exit 1
  fi
  xdg-open "$URL" >/dev/null 2>&1 &
fi
