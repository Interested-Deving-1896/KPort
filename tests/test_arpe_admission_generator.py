from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "arpe" / "scripts" / "generate-kport-admission.py"
SPEC = importlib.util.spec_from_file_location("generate_kport_admission", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class AdmissionGeneratorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.package = self.root / "packages" / "frameworks" / "tier1" / "karchive"
        self.package.mkdir(parents=True)
        self.pacscript = self.package / "karchive.pacscript"
        self.valid = '''pkgname="karchive"
pkgver="6.3.0"
url="https://invent.kde.org/frameworks/karchive"
source=("https://download.kde.org/karchive.tar.xz")
KCATEGORY="frameworks/tier1"
KCPU_MIN="x86-64-v1"
KPORT_ARPE_GIT_URL="https://invent.kde.org/frameworks/karchive.git"
KPORT_ARPE_GIT_REVISION="0123456789abcdef0123456789abcdef01234567"
'''
        self.pacscript.write_text(self.valid, encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def generate(self, **overrides):
        options = dict(
            pacscript=self.pacscript,
            repo_root=self.root,
            architecture="x86_64",
            target_triple="x86_64-linux-gnu",
            abi="gnu",
            qualification="declared",
            backend_version="2.3.0",
            policy_revision="policy-test-1",
            decision="admitted",
            evidence=["https://example.invalid/evidence/1"],
        )
        options.update(overrides)
        return MODULE.generate_record(**options)

    def test_generates_record_from_explicit_git_metadata(self):
        record = self.generate()
        self.assertEqual(record["source"]["kind"], "git")
        self.assertEqual(record["source"]["revision"], "0123456789abcdef0123456789abcdef01234567")
        self.assertEqual(record["package"]["category"], "frameworks/tier1")
        self.assertEqual(record["target"]["cpu_min"], "x86-64-v1")
        self.assertIsNone(record["target"]["gpu_min"])
        self.assertEqual(len(record["package"]["pacscript_sha256"]), 64)

    def test_documented_slotted_pacscript_filename_is_supported(self):
        slotted = self.package / "karchive-6.pacscript"
        slotted.write_text(self.valid, encoding="utf-8")
        record = self.generate(pacscript=slotted)
        self.assertEqual(record["package"]["name"], "karchive")
        self.assertTrue(record["package"]["pacscript_path"].endswith("karchive-6.pacscript"))

    def test_homepage_and_archive_are_not_inferred_as_git_source(self):
        self.pacscript.write_text(self.valid.replace(
            'KPORT_ARPE_GIT_URL="https://invent.kde.org/frameworks/karchive.git"\n'
            'KPORT_ARPE_GIT_REVISION="0123456789abcdef0123456789abcdef01234567"\n', ""
        ), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "KPORT_ARPE_GIT_URL"):
            self.generate()

    def test_standard_ssh_username_is_allowed(self):
        self.pacscript.write_text(self.valid.replace(
            "https://invent.kde.org/frameworks/karchive.git",
            "ssh://git@invent.kde.org/frameworks/karchive.git"
        ), encoding="utf-8")
        self.assertEqual(
            self.generate()["source"]["git_url"],
            "ssh://git@invent.kde.org/frameworks/karchive.git"
        )

    def test_mutable_revision_is_rejected(self):
        self.pacscript.write_text(self.valid.replace(
            "0123456789abcdef0123456789abcdef01234567", "main"
        ), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "full 40- or 64-hex"):
            self.generate()

    def test_credential_bearing_git_url_is_rejected(self):
        self.pacscript.write_text(self.valid.replace(
            "https://invent.kde.org/frameworks/karchive.git",
            "https://user:token@invent.kde.org/frameworks/karchive.git"
        ), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "credential-free"):
            self.generate()

    def test_dynamic_shell_assignment_is_not_evaluated(self):
        self.pacscript.write_text(self.valid.replace(
            'KPORT_ARPE_GIT_URL="https://invent.kde.org/frameworks/karchive.git"',
            'KPORT_ARPE_GIT_URL="$(cat source-url)"'
        ), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "dynamic shell expansion is unsupported"):
            self.generate()

    def test_category_must_match_directory(self):
        self.pacscript.write_text(self.valid.replace(
            'KCATEGORY="frameworks/tier1"', 'KCATEGORY="plasma"'
        ), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "category directory"):
            self.generate()

    def test_architecture_must_be_explicit_and_supported(self):
        with self.assertRaisesRegex(ValueError, "unsupported architecture"):
            self.generate(architecture="armv7")

    def test_cpu_tier_must_match_explicit_architecture(self):
        self.pacscript.write_text(self.valid.replace(
            'KCPU_MIN="x86-64-v1"', 'KCPU_MIN="aarch64-v8"'
        ), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "KCPU_MIN"):
            self.generate()

    def test_target_triple_must_match_explicit_architecture(self):
        with self.assertRaisesRegex(ValueError, "target triple prefix"):
            self.generate(target_triple="aarch64-linux-gnu")

    def test_pacscript_symlink_is_rejected(self):
        target = self.package / "real.pacscript"
        target.write_text(self.valid, encoding="utf-8")
        self.pacscript.unlink()
        self.pacscript.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "must not be a symlink"):
            self.generate()


if __name__ == "__main__":
    unittest.main()
