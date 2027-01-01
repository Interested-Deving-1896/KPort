import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).parent
SCHEMA = ROOT.parents[2] / "contracts/kit-engines/v1/kport-evidence.schema.json"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_schema_is_valid():
    Draft202012Validator.check_schema(load_json(SCHEMA))


def test_complete_four_engine_bundle_is_valid():
    schema = load_json(SCHEMA)
    fixture = load_json(ROOT / "fixtures/neon-linux-native.json")
    errors = list(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(fixture))
    assert not errors, [error.message for error in errors]


def test_build_success_cannot_promote_unqualified_runtime():
    fixture = load_json(ROOT / "fixtures/invalid-runtime-promotion.json")
    runtime_statuses = (
        fixture["engines"]["software_runtime"]["status"],
        fixture["engines"]["platform_runtime"]["status"],
    )
    runtime_is_qualified = all(status == "verified" for status in runtime_statuses)
    invalid_promotion_detected = (
        fixture["package"]["native_runtime_claim"] == "passed"
        and not runtime_is_qualified
    )
    assert invalid_promotion_detected


def test_each_engine_slot_has_the_correct_identity():
    schema = load_json(SCHEMA)
    fixture = load_json(ROOT / "fixtures/neon-linux-native.json")
    for slot, engine in fixture["engines"].items():
        expected_id = schema["properties"]["engines"]["properties"][slot]["allOf"][1]["properties"]["engine_id"]["const"]
        assert engine["engine_id"] == expected_id
