import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "arpe/scripts/validate-kport-admission.py"
SPEC = importlib.util.spec_from_file_location("admission", SCRIPT)
admission = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(admission)


def valid_record():
    return {
        "contract_version": "1.0.0",
        "package": {
            "name": "demo", "version": "1.2.3", "category": "gear",
            "pacscript_path": "packages/gear/demo/demo.pacscript",
            "pacscript_sha256": "a" * 64,
        },
        "source": {
            "kind": "git", "git_url": "https://example.invalid/demo.git",
            "revision": "b" * 40, "subdirectory": None,
        },
        "target": {
            "architecture": "x86_64", "target_triple": "x86_64-linux-gnu",
            "abi": "gnu", "cpu_min": "x86-64-v1", "gpu_min": "gpu-sw",
            "qualification": "declared",
        },
        "backend": {"name": "pacstall", "version": "1", "package_format": "deb"},
        "admission": {"decision": "admitted", "policy_revision": "test-policy-1", "evidence": ["fixture"]},
    }


class AdmissionTests(unittest.TestCase):
    def test_valid_record(self):
        self.assertEqual(admission.validate(valid_record()), [])

    def test_rejects_homepage_as_missing_git_source(self):
        record = valid_record()
        record["source"] = {"kind": "archive", "git_url": "https://example.invalid"}
        self.assertTrue(admission.validate(record))

    def test_rejects_mutable_revision(self):
        record = valid_record()
        record["source"]["revision"] = "main"
        self.assertTrue(any("immutable" in e for e in admission.validate(record)))

    def test_rejects_url_credentials(self):
        record = valid_record()
        record["source"]["git_url"] = "https://user:token@example.invalid/repo.git"
        self.assertTrue(any("credential-free" in e for e in admission.validate(record)))

    def test_allows_standard_ssh_username(self):
        record = valid_record()
        record["source"]["git_url"] = "ssh://git@example.invalid/demo.git"
        self.assertEqual(admission.validate(record), [])

    def test_rejects_https_username(self):
        record = valid_record()
        record["source"]["git_url"] = "https://user@example.invalid/demo.git"
        self.assertTrue(any("credential-free" in e for e in admission.validate(record)))

    def test_rejects_target_triple_architecture_mismatch(self):
        record = valid_record()
        record["target"]["target_triple"] = "aarch64-linux-gnu"
        self.assertTrue(any("triple prefix" in e for e in admission.validate(record)))

    def test_rejects_cpu_tier_for_wrong_architecture(self):
        record = valid_record()
        record["target"]["cpu_min"] = "aarch64-v8"
        self.assertTrue(any("cpu_min" in e for e in admission.validate(record)))

    def test_rejects_i686_vulkan_gpu_tier(self):
        record = valid_record()
        record["target"].update({
            "architecture": "i686",
            "target_triple": "i686-linux-gnu",
            "cpu_min": "i686-baseline",
            "gpu_min": "gpu-vk12",
        })
        self.assertTrue(any("i686 GPU" in e for e in admission.validate(record)))

    def test_rejects_unknown_architecture(self):
        record = valid_record()
        record["target"]["architecture"] = "mips"
        self.assertTrue(any("architecture" in e for e in admission.validate(record)))

    def test_rejects_unqualified_or_unapproved_backend(self):
        record = valid_record()
        record["backend"]["name"] = "rpm"
        self.assertTrue(any("backend" in e for e in admission.validate(record)))

    def test_rejects_non_admitted_policy(self):
        record = valid_record()
        record["admission"]["decision"] = "needs_review"
        self.assertTrue(any("decision" in e for e in admission.validate(record)))


if __name__ == "__main__":
    unittest.main()
