#!/usr/bin/env bash
# Reject distro-specific values used as source-code fallback defaults in vendor/.
# Source snapshots are not engines: the KDE Neon Debian source archive is
# intentionally distro-specific and is excluded by an explicit path allowlist.
set -euo pipefail

if [[ $# -gt 0 && -n "$1" ]]; then TARGET="$1"; else TARGET=vendor; fi
python3 - "$TARGET" <<'PY'
import os
import re
import sys

target = os.path.normpath(sys.argv[1])
vendor_root = os.path.normpath("vendor")
excluded = os.path.normpath("vendor/neon-neon-repositories")

if os.path.isabs(target) or os.path.commonpath([vendor_root, target]) != vendor_root:
    raise SystemExit("ERROR: scan target must be vendor/ or a subdirectory of vendor/")
if not os.path.isdir(target):
    raise SystemExit(f"ERROR: vendor scan target does not exist: {target}")

if target == excluded or target.startswith(excluded + os.sep):
    print(f"SKIP: {target} is a pinned upstream source snapshot, not an agnostic vendor engine")
    raise SystemExit(0)

distro_or_url = (
    r"(?:ubuntu|debian|fedora|archlinux|opensuse|suse|gentoo|alpine|rocky|"
    r"almalinux|rhel|centos|linuxmint|manjaro|nixos|pop!_os|zorin|"
    r"archive\.ubuntu\.com|security\.ubuntu\.com|deb\.debian\.org|"
    r"download\.opensuse\.org|mirrors\.fedora\.project)"
)
patterns = [
    re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*:-[^}]*" + distro_or_url + r"[^}]*\}", re.I),
    re.compile(r"\|\|\s*['\"][^'\"]*" + distro_or_url + r"[^'\"]*['\"]", re.I),
    re.compile(r"\?\?\s*['\"][^'\"]*" + distro_or_url + r"[^'\"]*['\"]", re.I),
]
extensions = {".sh", ".bash", ".yml", ".yaml", ".ts", ".tsx", ".js", ".jsx"}
findings = []
for root, dirs, files in os.walk(target, followlinks=False):
    dirs[:] = [
        name for name in dirs
        if not os.path.islink(os.path.join(root, name))
        and os.path.normpath(os.path.join(root, name)) != excluded
    ]
    for name in files:
        path = os.path.join(root, name)
        if os.path.islink(path) or os.path.splitext(name)[1].lower() not in extensions:
            continue
        try:
            with open(path, encoding="utf-8", errors="replace") as stream:
                for number, line in enumerate(stream, 1):
                    if any(pattern.search(line) for pattern in patterns):
                        findings.append((path, number, line.rstrip()))
        except OSError as error:
            raise SystemExit(f"ERROR: cannot scan {path}: {error}")

if findings:
    for path, number, line in findings:
        print(f"{path}:{number}: {line}")
    raise SystemExit(f"FAIL: {len(findings)} distro-specific fallback default(s) found")
print(f"PASS: no distro-specific fallback defaults found under {target} (source-only snapshot excluded)")
PY
