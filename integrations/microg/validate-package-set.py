#!/usr/bin/env python3
"""Validate a KPort MicroG APK package-set manifest without network access."""
from __future__ import annotations
import json, re, sys
from pathlib import Path

def validate(data):
 errors=[]
 if not isinstance(data,dict): return ["manifest root must be an object"]
 required={"schema_version","package_set_id","target_id","bdfs_namespace","android_api_level","abi","adapter_state","packages"}
 if set(data)!=required: errors.append("manifest keys must match the version 1.0 package-set contract")
 if data.get("schema_version")!="1.0": errors.append("unsupported schema_version")
 for key in ("package_set_id","target_id"):
  if not isinstance(data.get(key),str) or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,63}",data[key]): errors.append(f"invalid {key}")
 target=data.get("target_id")
 if isinstance(target,str) and data.get("bdfs_namespace")!=f"var/lib/bdfs/namespaces/microg/{target}": errors.append("bdfs_namespace must resolve to the target's canonical MicroG namespace")
 if isinstance(data.get("android_api_level"),bool) or not isinstance(data.get("android_api_level"),int) or data["android_api_level"]<1: errors.append("android_api_level must be a positive integer")
 if data.get("abi") not in {"arm64-v8a","armeabi-v7a","x86_64","x86"}: errors.append("unsupported abi")
 if data.get("adapter_state") not in {"contract-only","ready-for-verified-artifacts"}: errors.append("unsupported adapter_state")
 if not isinstance(data.get("packages"),list): return errors+["packages must be an array"]
 seen=set()
 for index,item in enumerate(data["packages"]):
  prefix=f"packages[{index}]"
  if not isinstance(item,dict): errors.append(f"{prefix} must be an object"); continue
  keys={"package_id","package_name","version","apk_path","sha256","signing_certificate_sha256","source_commit","bdfs_artifact_ref","qualification"}
  if set(item)!=keys: errors.append(f"{prefix} has missing or unexpected keys"); continue
  for key,pattern in (("package_id",r"[a-z0-9][a-z0-9._-]{1,63}"),("package_name",r"[A-Za-z][A-Za-z0-9_.]*"),("sha256",r"[a-f0-9]{64}"),("signing_certificate_sha256",r"[a-f0-9]{64}"),("source_commit",r"[a-f0-9]{40}")):
   if not isinstance(item[key],str) or not re.fullmatch(pattern,item[key]): errors.append(f"{prefix}.{key} is invalid")
  if not isinstance(item["version"],str) or not item["version"].strip(): errors.append(f"{prefix}.version is required")
  apk=item["apk_path"]
  if not isinstance(apk,str) or apk.startswith("/") or ".." in Path(apk).parts or not apk.endswith(".apk"): errors.append(f"{prefix}.apk_path must be a safe relative APK path")
  if not isinstance(item["bdfs_artifact_ref"],str) or not item["bdfs_artifact_ref"].strip(): errors.append(f"{prefix}.bdfs_artifact_ref is required")
  if item["qualification"]!="verified": errors.append(f"{prefix} is not verified and cannot be delivered")
  if item["package_id"] in seen: errors.append(f"{prefix}.package_id is duplicated")
  seen.add(item["package_id"])
 if data.get("adapter_state")=="ready-for-verified-artifacts" and not data["packages"]: errors.append("ready adapter requires at least one verified package")
 return errors

def main():
 if len(sys.argv)!=2: print("usage: validate-package-set.py PACKAGE_SET.json",file=sys.stderr); return 2
 try: data=json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
 except (OSError,json.JSONDecodeError) as exc: print(f"cannot read package set: {exc}",file=sys.stderr); return 1
 errors=validate(data)
 if errors:
  for error in errors: print(f"ERROR: {error}",file=sys.stderr)
  return 1
 print(f"MicroG package set valid: {data['package_set_id']} ({len(data['packages'])} package(s))")
 return 0
if __name__=="__main__": raise SystemExit(main())
