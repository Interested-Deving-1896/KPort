#!/usr/bin/env python3
"""Validate KPort repository-health policy without network or package operations."""
from __future__ import annotations
import json
import sys
from pathlib import Path
from typing import Any

POLICY = Path(__file__).resolve().parents[1] / "config/repository-health-policy.json"
REQUIRED_STATES = {"healthy", "degraded", "unavailable", "stale", "inconsistent", "untrusted"}
REQUIRED_DOMAINS = {"kport_git_overlay", "kde_neon_binary_archive", "package_artifact_and_dependency_closure"}
REQUIRED_BINDINGS = {"endpoint_identity", "source_origin", "suite", "component", "architecture", "metadata_digest", "observed_at"}

def validate(policy: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(policy, dict):
        return ["policy must be a JSON object"]
    def require(condition: bool, message: str) -> None:
        if not condition:
            errors.append(message)
    require(policy.get("schema_version") == "kport-repository-health-policy/v1", "unsupported schema_version")
    require(policy.get("status") == "contract_only_not_enforced", "status must remain contract_only_not_enforced")
    require(set(policy.get("domains", [])) == REQUIRED_DOMAINS, "domains must enumerate the three independent availability domains")
    require(set(policy.get("health_states", [])) == REQUIRED_STATES, "health_states must contain the six defined states")
    require(REQUIRED_BINDINGS.issubset(set(policy.get("observation_binding", []))), "observation_binding is incomplete")
    rules = policy.get("rules")
    require(isinstance(rules, dict), "rules must be an object")
    if isinstance(rules, dict):
        retry = rules.get("retry", {})
        require(retry.get("allowed_methods") == ["GET", "HEAD"], "retry must be restricted to GET and HEAD")
        for key in ("bounded", "exponential_backoff", "jitter", "honor_retry_after"):
            require(retry.get(key) is True, f"retry.{key} must be true")
        require(retry.get("unbounded_retry") is False, "unbounded retry must be disabled")
        cache = rules.get("cache", {})
        require(cache.get("last_known_good_allowed_for_diagnostic_display") is True, "last-known-good cache may only be diagnostic")
        require(cache.get("must_display_observed_at") is True, "cached observations must display observed_at")
        require(cache.get("stale_data_authorizes_install_or_upgrade") is False, "stale data must never authorize install or upgrade")
        require(cache.get("partial_metadata_accepted") is False, "partial metadata must not be accepted")
        fallback = rules.get("fallback", {})
        require(fallback.get("automatic_arbitrary_mirror_selection") is False, "arbitrary mirror selection must be disabled")
        require(fallback.get("requires_explicit_configuration") is True, "fallback must require explicit configuration")
        require(fallback.get("requires_verified_origin_suite_component_architecture_snapshot") is True, "fallback identity tuple must be verified")
        require(fallback.get("requires_independent_signature_validation") is True, "fallback must require independent signature validation")
        trust = rules.get("trust", {})
        require(trust.get("signature_or_digest_failure_state") == "untrusted", "signature/digest failures must map to untrusted")
        require(trust.get("transport_failure_may_be_reported_as_missing_package") is False, "transport failure must not be reported as package absence")
        require(trust.get("apt_signature_and_hash_checks_may_be_bypassed") is False, "APT signature/hash checks must not be bypassed")
        mutations = rules.get("mutations", {})
        for key in ("apt_source_edits", "key_installation_or_rotation", "apt_refresh", "package_transactions", "maintainer_script_execution"):
            require(mutations.get(key) is False, f"mutations.{key} must remain disabled")
    references = policy.get("references")
    require(isinstance(references, list) and len(references) == 4 and all(isinstance(item, str) and item.startswith("https://") for item in references), "references must retain all four HTTPS source URLs")
    return errors

def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else POLICY
    try:
        with path.open(encoding="utf-8") as stream:
            policy = json.load(stream)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"repository health policy: {exc}", file=sys.stderr)
        return 2
    errors = validate(policy)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"Validated repository health policy: {path}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
