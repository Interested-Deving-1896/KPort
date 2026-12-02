"""Offline tests for the KPort MicroG package-set contract."""
import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("validate-package-set.py")
SPEC = importlib.util.spec_from_file_location("validate_package_set", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def example():
    return {
        "schema_version": "1.0",
        "package_set_id": "microg-example-lineageos-arm64",
        "target_id": "example-lineageos-arm64",
        "bdfs_namespace": "var/lib/bdfs/namespaces/microg/example-lineageos-arm64",
        "android_api_level": 35,
        "abi": "arm64-v8a",
        "adapter_state": "contract-only",
        "packages": [],
    }


def verified_package(package_id="gmscore", package_name="org.microg.gms",
                     apk_path="artifacts/GmsCore.apk"):
    return {
        "package_id": package_id,
        "package_name": package_name,
        "version": "1.0",
        "apk_path": apk_path,
        "sha256": "a" * 64,
        "signing_certificate_sha256": "b" * 64,
        "source_commit": "c" * 40,
        "bdfs_artifact_ref": "bdfs://microg/gmscore",
        "qualification": "verified",
    }


class PackageSetTests(unittest.TestCase):
    def test_empty_contract_only_manifest_is_valid(self):
        self.assertEqual(MODULE.validate(example()), [])

    def test_verified_package_is_valid_in_ready_state(self):
        data = example()
        data["adapter_state"] = "ready-for-verified-artifacts"
        data["packages"] = [verified_package()]
        self.assertEqual(MODULE.validate(data), [])

    def test_rejects_unverified_package(self):
        data = example()
        package = verified_package()
        package["qualification"] = "unverified"
        data["packages"] = [package]
        self.assertTrue(any("not verified" in error for error in MODULE.validate(data)))

    def test_rejects_path_traversal(self):
        data = example()
        package = verified_package(apk_path="../GmsCore.apk")
        data["adapter_state"] = "ready-for-verified-artifacts"
        data["packages"] = [package]
        self.assertTrue(any("safe relative" in error for error in MODULE.validate(data)))

    def test_rejects_windows_path_separators(self):
        self.assertFalse(MODULE._safe_apk_path(r"artifacts\\GmsCore.apk"))

    def test_rejects_non_normalized_and_non_apk_paths(self):
        for path in ("artifacts//GmsCore.apk", "./GmsCore.apk", "artifacts/GmsCore.zip"):
            with self.subTest(path=path):
                self.assertFalse(MODULE._safe_apk_path(path))

    def test_rejects_control_characters(self):
        self.assertFalse(MODULE._safe_apk_path("artifacts/GmsCore.apk\\n"))

    def test_rejects_duplicate_package_ids_names_and_paths(self):
        data = example()
        data["adapter_state"] = "ready-for-verified-artifacts"
        data["packages"] = [
            verified_package(),
            verified_package(package_id="gmscore-2"),
        ]
        errors = MODULE.validate(data)
        self.assertTrue(any("package_name is duplicated" in error for error in errors))
        self.assertTrue(any("apk_path is duplicated" in error for error in errors))

    def test_ready_requires_package(self):
        data = example()
        data["adapter_state"] = "ready-for-verified-artifacts"
        self.assertTrue(any("requires at least one" in error for error in MODULE.validate(data)))

    def test_contract_only_cannot_carry_deliverables(self):
        data = example()
        data["packages"] = [verified_package()]
        self.assertTrue(any("must not contain" in error for error in MODULE.validate(data)))

    def test_rejects_boolean_android_api_level(self):
        data = example()
        data["android_api_level"] = True
        self.assertTrue(any("positive integer" in error for error in MODULE.validate(data)))

    def test_rejects_untyped_namespace_abi_and_adapter_state(self):
        data = example()
        data["bdfs_namespace"] = ["not", "a", "path"]
        data["abi"] = {"unexpected": "object"}
        data["adapter_state"] = ["unexpected"]
        errors = MODULE.validate(data)
        self.assertTrue(any("bdfs_namespace" in error for error in errors))
        self.assertTrue(any("unsupported abi" in error for error in errors))
        self.assertTrue(any("unsupported adapter_state" in error for error in errors))

    def test_rejects_duplicate_package_id(self):
        data = example()
        data["adapter_state"] = "ready-for-verified-artifacts"
        data["packages"] = [
            verified_package(),
            verified_package(package_name="org.microg.other", apk_path="other.apk"),
        ]
        errors = MODULE.validate(data)
        self.assertTrue(any("package_id is duplicated" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
