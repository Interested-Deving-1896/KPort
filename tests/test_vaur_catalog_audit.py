import importlib.util
import unittest
from datetime import datetime, timezone

SPEC = importlib.util.spec_from_file_location(
    "vaur_catalog_audit", "scripts/kport/vaur-catalog-audit.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def snapshot(package):
    return {
        "schema": "kport.vaur-package-evidence.v1",
        "source": {
            "repository": "bflycomputer/vaur",
            "commit": "5b6057d61fa5f0120ad89f87f09040ad0d5b8d48",
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
        },
        "packages": [package],
    }


def package(**overrides):
    value = {
        "name": "example",
        "status": "safe",
        "architectures": ["x86_64", "aarch64"],
        "metadata_reproducible": True,
        "source_pin_policy": "pinned",
        "reviewed_by": ["reviewer-a"],
        "review_score": 2,
    }
    value.update(overrides)
    return value


class VaurCatalogAuditTests(unittest.TestCase):
    def test_safe_pinned_package_is_reported_as_evidence(self):
        report = MODULE.validate(snapshot(package()))
        self.assertTrue(report["valid"])
        self.assertEqual(report["counts"]["safe"], 1)
        self.assertEqual(
            report["packages"][0]["review_score_semantics"],
            "evidence_only_not_a_policy_threshold",
        )

    def test_held_package_is_never_promoted(self):
        report = MODULE.validate(snapshot(package(status="held")))
        self.assertEqual(report["counts"]["held"], 1)

    def test_unknown_pin_policy_requires_review(self):
        report = MODULE.validate(snapshot(package(source_pin_policy="unknown")))
        self.assertEqual(report["counts"]["review_required"], 1)

    def test_unreproducible_metadata_requires_review(self):
        report = MODULE.validate(snapshot(package(metadata_reproducible=False)))
        self.assertEqual(report["counts"]["review_required"], 1)

    def test_unapproved_repository_is_rejected(self):
        data = snapshot(package())
        data["source"]["repository"] = "attacker/vaur"
        self.assertFalse(MODULE.validate(data)["valid"])

    def test_non_immutable_commit_is_rejected(self):
        data = snapshot(package())
        data["source"]["commit"] = "main"
        self.assertFalse(MODULE.validate(data)["valid"])

    def test_duplicate_package_names_are_rejected(self):
        data = snapshot(package())
        data["packages"].append(package())
        self.assertFalse(MODULE.validate(data)["valid"])

    def test_maintainer_exception_requires_consumer_review(self):
        report = MODULE.validate(snapshot(package(
            source_pin_policy="maintainer_approved_exception"
        )))
        self.assertEqual(report["counts"]["review_required"], 1)


if __name__ == "__main__":
    unittest.main()
