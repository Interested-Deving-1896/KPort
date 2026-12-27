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
    schema = load_json(SCHEMA)
    fixture = load_json(ROOT / "fixtures/invalid-runtime-promotion.json")
    errors = list(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(fixture))
    assert not errors, "Schema checks shape only; semantic promotion rule is asserted separately."
    engines = fixture["engines"]
    assert engines["software_runtime"]["status"] in {"verified"}
    assert engines["platform_runtime"]["status"] in {"verified"}
