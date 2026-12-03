#!/usr/bin/env python3
"""Validate the documented read-only KPort Discover API v1 schema and fixtures."""
import json
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "docs/integrations/schemas/discover-read-api-v1.schema.json"
FIXTURES = ROOT / "tests/fixtures/discover-api/v1"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    schema = load(SCHEMA)
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)

    for name in ("capabilities-success.json", "package-success.json"):
        errors = sorted(validator.iter_errors(load(FIXTURES / name)), key=lambda error: list(error.path))
        if errors:
            raise AssertionError(f"{name} should validate: {errors[0].message}")

    invalid = FIXTURES / "mutation-method-invalid.json"
    if validator.is_valid(load(invalid)):
        raise AssertionError("Mutation method must not validate against the read-only API schema")

    print("Discover read-only API schema and positive/negative fixtures are valid.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
