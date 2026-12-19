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
        "name": "example", "status": "safe",
        "architectures": ["x86_64", "aarch64"],
        "metadata_reproducible": True, "source_pin_policy": "pinned",
        "reviewed_by": ["reviewer-a"], "review_score": 2,
        "kport_scope": "kde_framework", "technologies": ["KDE Frameworks", "Qt"],
    }
    value.update(overrides)
    return value


class VaurCatalogAuditTests(unittest.TestCase):
    def test_safe_pinned_kde_package_is_reported_as_evidence(self):
        report = MODULE.validate(snapshot(package()))
        self.assertTrue(report["valid"])
        self.assertEqual(report["counts"]["safe"], 1)
        self.assertEqual(report["scope"], "kde_first_qt_qml_only")
        self.assertEqual(report["packages"][0]["review_score_semantics"],
                         "evidence_only_not_a_policy_threshold")

    def test_held_kde_package_is_never_promoted(self):
        self.assertEqual(MODULE.validate(snapshot(package(status="held")))["counts"]["held"], 1)

    def test_held_package_remains_held_without_scope_metadata(self):
        data = package(status="held")
        del data["kport_scope"]
        del data["technologies"]
        report = MODULE.validate(snapshot(data))
        self.assertEqual(report["counts"]["held"], 1)
        self.assertEqual(report["packages"][0]["disposition"], "held")

    def test_held_out_of_scope_package_remains_held(self):
        report = MODULE.validate(snapshot(package(
            status="held", kport_scope="generic_cli", technologies=["Arch Linux"]
        )))
        self.assertEqual(report["counts"]["held"], 1)
        self.assertEqual(report["packages"][0]["disposition"], "held")

    def test_unknown_pin_policy_requires_review(self):
        self.assertEqual(MODULE.validate(snapshot(package(source_pin_policy="unknown")))["counts"]["review_required"], 1)

    def test_unreproducible_metadata_requires_review(self):
        self.assertEqual(MODULE.validate(snapshot(package(metadata_reproducible=False)))["counts"]["review_required"], 1)

    def test_generic_arch_package_is_excluded_even_if_vaur_marks_safe(self):
        report = MODULE.validate(snapshot(package(kport_scope="generic_cli", technologies=["Arch Linux"])))
        self.assertEqual(report["counts"]["excluded_out_of_scope"], 1)

    def test_missing_kde_scope_requires_review_not_admission(self):
        data = package()
        del data["kport_scope"]
        del data["technologies"]
        self.assertEqual(MODULE.validate(snapshot(data))["counts"]["review_required"], 1)

    def test_unapproved_technology_is_excluded(self):
        self.assertEqual(MODULE.validate(snapshot(package(technologies=["GNOME"])))["counts"]["excluded_out_of_scope"], 1)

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
        report = MODULE.validate(snapshot(package(source_pin_policy="maintainer_approved_exception")))
        self.assertEqual(report["counts"]["review_required"], 1)


if __name__ == "__main__":
    unittest.main()
