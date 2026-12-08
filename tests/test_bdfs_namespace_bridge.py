# SPDX-License-Identifier: MIT
"""Tests for the static, fail-closed KPort/BDFS namespace bridge."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("bdfs_namespace_bridge", ROOT / "scripts/bdfs-namespace-bridge.py")
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.namespace = self.root / "blend"
        self.package = self.repo / "packages/frameworks/tier1/example/example.pacscript"
        self.package.parent.mkdir(parents=True)
        self.package.write_text('pkgname="example"\npkgver="1.2.3"\npkgdesc="Example"\nurl="https://example.invalid"\nlicense=("MIT")\ndepends=("qt6-base")\nKUSE=(\n "+wayland"\n "-x11"\n)\nbuild() { echo unsafe }\n', encoding="utf-8")
        (self.namespace / "exchange/kport/inbound").mkdir(parents=True)
        (self.namespace / "exchange/kport/outbound").mkdir(parents=True)
        self.mountinfo = self.root / "mountinfo"
        self.mountinfo.write_text(f"36 25 0:32 / {self.namespace.resolve()} rw - bdfs_blend none rw" + chr(10), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_static_parser_extracts_only_literal_metadata(self):
        metadata = MODULE.parse_pacscript(self.package)
        self.assertEqual(metadata["pkgname"], "example")
        self.assertEqual(metadata["depends"], ["qt6-base"])
        self.assertEqual(metadata["KUSE"], ["+wayland", "-x11"])

    def test_rejects_dynamic_metadata(self):
        self.package.write_text('pkgname="$(touch /tmp/pwned)"\n', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "dynamic"):
            MODULE.parse_pacscript(self.package)

    def test_export_requires_confirmation_and_pins_source_revision(self):
        with self.assertRaisesRegex(ValueError, "confirm-write"):
            MODULE.export_catalog(self.repo, self.namespace, False, "a" * 40, self.mountinfo)
        target = MODULE.export_catalog(self.repo, self.namespace, True, "a" * 40, self.mountinfo)
        document = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(document["record_type"], "kport-package-catalog")
        self.assertEqual(document["trust_state"], "quarantined")
        record = document["records"][0]
        self.assertEqual(record["trust_state"], "quarantined")
        self.assertEqual(record["source_revision"], "a" * 40)

    def test_consumer_accepts_only_eligible_reviewed_descriptors(self):
        descriptor = {
            "record_type": "verified-artifact-descriptor", "artifact_id": "artifact-1",
            "sha256": "b" * 64, "format": "tar", "architecture": "amd64",
            "board": "fixture-board", "release": "fixture-release",
            "source_revision": "a" * 40, "source_tree_digest": "sha256:" + "c" * 64,
            "license_status": "reviewed", "producer": "BDFS", "trust_state": "eligible"
        }
        outbound = self.namespace / "exchange/kport/outbound/artifact.json"
        outbound.write_text(json.dumps(descriptor), encoding="utf-8")
        output = self.root / "accepted.json"
        self.assertEqual(MODULE.consume_verified(self.namespace, output, self.mountinfo), 1)
        self.assertEqual(len(json.loads(output.read_text())["accepted_artifacts"]), 1)

    def test_rejects_non_bdfs_mount(self):
        fake = self.root / "not-bdfs-mountinfo"
        fake.write_text(f"36 25 0:32 / {self.namespace.resolve()} rw - ext4 /dev/fake rw" + chr(10))
        with self.assertRaisesRegex(ValueError, "not an active"):
            MODULE.verify_bdfs_mount(self.namespace, fake)

    def test_consumer_ignores_quarantined_artifacts(self):
        descriptor = {
            "record_type": "verified-artifact-descriptor", "artifact_id": "artifact-2",
            "sha256": "b" * 64, "format": "tar", "architecture": "amd64",
            "board": "fixture-board", "release": "fixture-release",
            "source_revision": "a" * 40, "source_tree_digest": "sha256:" + "c" * 64,
            "license_status": "pending", "producer": "BDFS", "trust_state": "quarantined"
        }
        (self.namespace / "exchange/kport/outbound/quarantined.json").write_text(json.dumps(descriptor))
        output = self.root / "empty.json"
        self.assertEqual(MODULE.consume_verified(self.namespace, output, self.mountinfo), 0)


if __name__ == "__main__":
    unittest.main()
