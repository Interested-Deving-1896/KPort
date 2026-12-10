#!/usr/bin/env python3
"""Fail-closed, offline AHE compatibility check against a KPort platform profile."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

class CompatibilityError(ValueError): pass

def evaluate(envelope: dict, profile: dict) -> dict:
    if envelope.get("schema_id") != "org.openos.agnostic-handoff" or envelope.get("schema_version") != "1.0.0":
        raise CompatibilityError("unsupported handoff schema")
    req = envelope.get("requirements") or {}
    if not isinstance(req, dict) or not isinstance(profile, dict):
        raise CompatibilityError("requirements and profile must be objects")
    checks = []
    for key in ("architecture", "os_family", "minimum_consumer_version", "kernel_release", "kernel_abi"):
        requested = req.get(key)
        if requested is None: continue
        actual_key = "consumer_version" if key == "minimum_consumer_version" else key
        actual = profile.get(actual_key)
        ok = actual == requested if key != "minimum_consumer_version" else _version_at_least(actual, requested)
        checks.append({"requirement": key, "requested": requested, "actual": actual, "status": "pass" if ok else "fail"})
    supported_firmware = set(profile.get("firmware_constraints", []))
    for constraint in req.get("firmware_constraints", []):
        ok = constraint in supported_firmware
        checks.append({"requirement": "firmware_constraints", "requested": constraint, "status": "pass" if ok else "fail"})
    verified = set(profile.get("verified_hardware_capabilities", []))
    detected = set(profile.get("detected_hardware_capabilities", []))
    for capability in req.get("hardware_capabilities", []):
        ok = capability in verified
        checks.append({"requirement": "hardware_capability", "requested": capability,
                       "detected": capability in detected, "verified": ok, "status": "pass" if ok else "fail"})
    for capability in req.get("capabilities", []):
        supported = set(profile.get("capabilities", []))
        ok = capability in supported
        checks.append({"requirement": "capability", "requested": capability, "status": "pass" if ok else "fail"})
    return {"compatible": all(c["status"] == "pass" for c in checks), "checks": checks,
            "authority": "compatibility-evidence-only", "privileged_actions_performed": False}

def _version_at_least(actual, minimum):
    if not isinstance(actual, str) or not isinstance(minimum, str): return False
    import re
    def parts(v):
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){0,3}", v): return None
        return tuple(int(x) for x in v.split("."))
    a, b = parts(actual), parts(minimum)
    if a is None or b is None: return False
    n = max(len(a), len(b))
    return a + (0,) * (n-len(a)) >= b + (0,) * (n-len(b))

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--envelope", required=True, type=Path)
    p.add_argument("--profile", required=True, type=Path)
    a=p.parse_args(argv)
    try:
        envelope=json.loads(a.envelope.read_text(encoding="utf-8"))
        profile=json.loads(a.profile.read_text(encoding="utf-8"))
        result=evaluate(envelope,profile)
        print(json.dumps(result,sort_keys=True))
        return 0 if result["compatible"] else 2
    except (OSError,json.JSONDecodeError,CompatibilityError) as exc:
        print(json.dumps({"compatible":False,"error":str(exc)},sort_keys=True),file=sys.stderr)
        return 2
if __name__=="__main__": raise SystemExit(main())
