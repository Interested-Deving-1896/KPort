#!/usr/bin/env python3
"""Validate KPort's read-only KDE Neon APT catalog."""
from pathlib import Path
import sys, yaml
ROOT=Path(__file__).resolve().parents[1]
REQUIRED={"ubuntu-noble-main","ubuntu-noble-security","neon-user","neon-testing","neon-developer-stable","neon-developer-unstable","mozilla-firefox","ubuntu-ddebs"}
def main():
    with (ROOT/"config/apt-repositories.yml").open(encoding="utf-8") as f: c=yaml.safe_load(f)
    if not isinstance(c,dict) or c.get("schema_version")!=1 or c.get("catalog_id")!="kde-neon-apt-repositories": raise ValueError("invalid catalog identity/version")
    rs=c.get("repositories")
    if not isinstance(rs,list) or any(not isinstance(r,dict) for r in rs): raise ValueError("repositories must be mappings")
    ids=[r.get("id") for r in rs]
    if len(ids)!=len(set(ids)): raise ValueError("repository IDs are not unique")
    if REQUIRED-set(ids): raise ValueError("missing IDs: "+", ".join(sorted(REQUIRED-set(ids))))
    for r in rs:
        rid=r["id"]
        for k in ("uri","suites","components","types","architectures","signed_by","provenance","editions"):
            if k not in r: raise ValueError(f"{rid}: missing {k}")
        if r.get("trust")!="unknown": raise ValueError(f"{rid}: trust must remain unknown until verification")
        if r.get("optional") and r.get("enabled_by_default") is not False: raise ValueError(f"{rid}: optional source must be disabled")
        if not str(r["uri"]).startswith(("https://","http://")): raise ValueError(f"{rid}: invalid URI")
    p=c.get("edition_profiles",{})
    if set(p)!={"user","testing","developer-stable","developer-unstable"}: raise ValueError("four edition mappings required")
    for name,profile in p.items():
        for rid in profile["repository_ids"]:
            if rid not in ids or name not in next(r for r in rs if r["id"]==rid)["editions"]: raise ValueError(f"{name}: invalid repository mapping {rid}")
    print(f"Validated {len(rs)} APT sources and four edition mappings (read-only)")
if __name__=="__main__":
    try: main()
    except (OSError,yaml.YAMLError,ValueError,KeyError,TypeError) as e: print(f"ERROR: {e}",file=sys.stderr); sys.exit(1)
