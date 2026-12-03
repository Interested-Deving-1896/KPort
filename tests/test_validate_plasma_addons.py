"""Unit tests for KPort's Plasma add-on admission registry."""
import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "validate-plasma-addons.py"
SPEC = importlib.util.spec_from_file_location("validate_plasma_addons", SCRIPT)
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)


def addon():
    return {
        "id": "com.github.flesheatingbug.elevenquick",
        "name": "Eleven Quick Settings",
        "kind": "plasma-applet",
        "source": {
            "repository": "https://github.com/Interested-Deving-1896/elevenquick",
            "revision": "22152151ebec4164774ff8ec6603d67f52b4c9ff",
            "upstream_project": "https://github.com/flesheatingbug/elevenquick",
        },
        "release": {
            "version": "1.5.0", "license": "GPL-2.0-or-later",
            "package_structure": "Plasma/Applet", "minimum_plasma_api": "6.0",
        },
        "compatibility": {"runtime": "plasma-6", "package_formats": []},
        "policy": {
            "default_enabled": False, "user_scope_only": True,
            "execute_upstream_installer_during_package_build": False,
            "execute_custom_tile_commands_as_root": False,
        },
        "qualification": {
            "status": "awaiting-verified-package-artifact",
            "artifact_url": None, "sha256": None,
        },
    }


class PlasmaAddonRegistryTests(unittest.TestCase):
    def test_pinned_optional_addon_is_valid(self):
        self.assertEqual(validator.validate({"schema_version": 1, "addons": [addon()]}), [])

    def test_unpinned_source_is_rejected(self):
        item = addon()
        item["source"]["revision"] = "main"
        self.assertTrue(any("full 40-character" in error for error in validator.validate({"schema_version": 1, "addons": [item]})))

    def test_default_enablement_is_rejected(self):
        item = addon()
        item["policy"]["default_enabled"] = True
        self.assertTrue(any("default_enabled" in error for error in validator.validate({"schema_version": 1, "addons": [item]})))

    def test_root_custom_commands_are_rejected(self):
        item = addon()
        item["policy"]["execute_custom_tile_commands_as_root"] = True
        self.assertTrue(any("never run as root" in error for error in validator.validate({"schema_version": 1, "addons": [item]})))

    def test_qualified_artifact_requires_digest(self):
        item = addon()
        item["qualification"] = {"status": "qualified", "artifact_url": "https://example.invalid/a.plasmoid", "sha256": None}
        self.assertTrue(any("verified SHA-256" in error for error in validator.validate({"schema_version": 1, "addons": [item]})))

    def test_duplicate_ids_are_rejected(self):
        self.assertTrue(any("duplicate add-on id" in error for error in validator.validate({"schema_version": 1, "addons": [addon(), addon()]})))


if __name__ == "__main__":
    unittest.main()
