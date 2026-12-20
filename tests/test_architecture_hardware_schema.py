"""Regression tests for the shared FSA–BDFS–KPort evidence schema."""
import json
from pathlib import Path

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schema" / "architecture-hardware-capability.schema.json"
SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
VALID_RECORD = {
    "contract_version": "1.0.0",
    "subject": {
        "architecture": "x86_64",
        "operating_environment": {
            "os": "Linux",
            "kernel": "6.12.0",
        },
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


def validator():
    return jsonschema.Draft202012Validator(
        SCHEMA, format_checker=jsonschema.FormatChecker()
    )


def test_valid_detection_record_is_accepted():
    validator().validate(VALID_RECORD)


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda value: value["qualification"].update(state="probably-supported"),
         "unknown qualification states are rejected"),
        (lambda value: value["evidence"].pop("method"),
         "evidence method is mandatory"),
        (lambda value: value.update(unreviewed_extra=True),
         "unknown top-level properties are rejected"),
        (lambda value: value["subject"]["accelerators"][0].update(status="verified"),
         "accelerator status must use the contract vocabulary"),
        (lambda value: value["evidence"].update(collected_at="not-a-date"),
         "collection timestamp must be RFC3339 date-time"),
    ],
)
def test_invalid_records_are_rejected(mutate, message):
    import copy

    record = copy.deepcopy(VALID_RECORD)
    mutate(record)
    errors = list(validator().iter_errors(record))
    assert errors, message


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


def test_riscv64gc_evidence_record_is_accepted_without_profile_claim():
    validator().validate(RISC_V_RECORD)


def test_riscv_gc_does_not_implicitly_claim_rva23():
    assert RISC_V_RECORD["subject"]["isa"]["profile_claim"] is None
    validator().validate(RISC_V_RECORD)


def test_verified_riscv_profile_requires_evidence_reference():
    import copy

    record = copy.deepcopy(RISC_V_RECORD)
    record["subject"]["isa"]["profile_claim"] = {
        "name": "RVA23S64",
        "conformance": "verified",
        "specification_url": "https://docs.riscv.org/reference/rva23/",
        "specification_version": "1.0",
    }
    assert list(validator().iter_errors(record))


def test_riscv_base_isa_and_xlen_must_agree():
    import copy

    record = copy.deepcopy(RISC_V_RECORD)
    record["subject"]["isa"]["base"] = "rv32i"
    assert list(validator().iter_errors(record))
