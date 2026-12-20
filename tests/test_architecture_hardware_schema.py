"""Regression tests for the shared FSA–BDFS–KPort evidence schema."""
import copy
import json
import re
import unittest
from datetime import datetime
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schema" / "architecture-hardware-capability.schema.json"
SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
VALID_RECORD = {
    "contract_version": "1.0.0",
    "subject": {
        "architecture": "x86_64",
        "operating_environment": {"os": "Linux", "kernel": "6.12.0"},
        "accelerators": [
            {"kind": "cpu", "vendor": "unknown", "model": None, "status": "detected"}
        ],
        "toolchain": {
            "compiler": "gcc",
            "version": "14",
            "target_triple": "x86_64-linux-gnu",
            "package_formats": ["deb"],
        },
    },
    "qualification": {
        "state": "detected",
        "scope": "kport-package",
        "constraints": [],
        "coverage_gaps": ["No native runtime test recorded"],
    },
    "evidence": {
        "source": "KPort hardware detector",
        "source_revision": "0123456789abcdef",
        "collected_at": "2026-11-27T17:00:00Z",
        "method": "host-probe",
        "test_id": "schema-fixture-001",
        "confidence": "medium",
        "notes": [],
    },
}

RISC_V_RECORD = {
    **VALID_RECORD,
    "subject": {
        **VALID_RECORD["subject"],
        "architecture": "riscv64",
        "abi": "lp64d",
        "endianness": "little",
        "word_size_bits": 64,
        "isa": {
            "family": "riscv",
            "base": "rv64i",
            "xlen": 64,
            "extensions": ["m", "a", "f", "d", "c", "zicsr", "zifencei"],
            "profile_claim": None,
        },
        "toolchain": {
            "compiler": "GCC",
            "version": "14",
            "target_triple": "riscv64-linux-gnu",
            "sysroot": "Debian Ports riscv64",
            "libc": "glibc",
            "package_formats": ["deb"],
        },
    },
}


FORMAT_CHECKER = jsonschema.FormatChecker()


@FORMAT_CHECKER.checks("date-time")
def is_rfc3339_date_time(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}(?:\\.\\d+)?(?:Z|[+-]\\d{2}:\\d{2})",
        value,
    ):
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def validator():
    return jsonschema.Draft202012Validator(SCHEMA, format_checker=FORMAT_CHECKER)


class ArchitectureHardwareSchemaTests(unittest.TestCase):
    def test_valid_detection_record_is_accepted(self):
        validator().validate(VALID_RECORD)

    def test_invalid_qualification_state_is_rejected(self):
        record = copy.deepcopy(VALID_RECORD)
        record["qualification"]["state"] = "probably-supported"
        with self.assertRaises(jsonschema.ValidationError):
            validator().validate(record)

    def test_evidence_method_is_mandatory(self):
        record = copy.deepcopy(VALID_RECORD)
        record["evidence"].pop("method")
        with self.assertRaises(jsonschema.ValidationError):
            validator().validate(record)

    def test_unknown_top_level_properties_are_rejected(self):
        record = copy.deepcopy(VALID_RECORD)
        record["unreviewed_extra"] = True
        with self.assertRaises(jsonschema.ValidationError):
            validator().validate(record)

    def test_accelerator_status_uses_contract_vocabulary(self):
        record = copy.deepcopy(VALID_RECORD)
        record["subject"]["accelerators"][0]["status"] = "verified"
        with self.assertRaises(jsonschema.ValidationError):
            validator().validate(record)

    def test_collection_timestamp_must_be_rfc3339(self):
        record = copy.deepcopy(VALID_RECORD)
        record["evidence"]["collected_at"] = "not-a-date"
        with self.assertRaises(jsonschema.ValidationError):
            validator().validate(record)

    def test_riscv64gc_evidence_record_is_accepted_without_profile_claim(self):
        validator().validate(RISC_V_RECORD)

    def test_riscv_gc_does_not_implicitly_claim_rva23(self):
        self.assertIsNone(RISC_V_RECORD["subject"]["isa"]["profile_claim"])
        validator().validate(RISC_V_RECORD)

    def test_verified_riscv_profile_requires_evidence_reference(self):
        record = copy.deepcopy(RISC_V_RECORD)
        record["subject"]["isa"]["profile_claim"] = {
            "name": "RVA23S64",
            "conformance": "verified",
            "specification_url": "https://docs.riscv.org/reference/rva23/",
            "specification_version": "1.0",
        }
        with self.assertRaises(jsonschema.ValidationError):
            validator().validate(record)

    def test_riscv_base_isa_and_xlen_must_agree(self):
        record = copy.deepcopy(RISC_V_RECORD)
        record["subject"]["isa"]["base"] = "rv32i"
        with self.assertRaises(jsonschema.ValidationError):
            validator().validate(record)


if __name__ == "__main__":
    unittest.main()
