# SPDX-License-Identifier: GPL-2.0-or-later
"""Regression tests for deterministic xnulinux source bundles."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "xnulinux_source_bundle", ROOT / "scripts/xnulinux-source-bundle.py"
)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class SourceBundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "xnulinux"
        self.source.mkdir()
        subprocess.run(["git", "init", "-q", str(self.source)], check=True)
        (self.source / "README.md").write_text("xnulinux source\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.source), "add", "."], check=True)
        env = dict(os.environ, GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="test@example.invalid",
                   GIT_COMMITTER_NAME="test", GIT_COMMITTER_EMAIL="test@example.invalid")
        subprocess.run(["git", "-C", str(self.source), "commit", "-qm", "fixture"], check=True, env=env)
        self.revision = subprocess.check_output(
            ["git", "-C", str(self.source), "rev-parse", "HEAD"], text=True
        ).strip()
        self.profile = self.root / "profile.json"
        self.profile.write_text(json.dumps({
            "schema_version": "1.0.0",
            "host": {"kernel_release": "fixture-kernel"},
            "xnulinux": {"source_revision": self.revision},
        }), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_bundle_is_deterministic_and_profile_bound(self):
        first, second = self.root / "one.tar.gz", self.root / "two.tar.gz"
        digest = MODULE.create_bundle(self.source, self.revision, self.profile, first)
        self.assertEqual(digest, MODULE.create_bundle(self.source, self.revision, self.profile, second))
        self.assertEqual(first.read_bytes(), second.read_bytes())

    def test_rejects_mismatched_source_revision(self):
        with self.assertRaisesRegex(ValueError, "does not match"):
            MODULE.create_bundle(self.source, "0" * 40, self.profile, self.root / "bad.tar.gz")

    def test_rejects_profile_for_another_source(self):
        profile = json.loads(self.profile.read_text(encoding="utf-8"))
        profile["xnulinux"]["source_revision"] = "1" * 40
        self.profile.write_text(json.dumps(profile), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "profile source_revision"):
            MODULE.create_bundle(self.source, self.revision, self.profile, self.root / "bad.tar.gz")


if __name__ == "__main__":
    unittest.main()
