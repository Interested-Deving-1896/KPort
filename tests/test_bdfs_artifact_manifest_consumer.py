import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BDFS = ROOT / "bdfs-contract"
SCRIPT = ROOT / "scripts/validate-bdfs-artifact-manifest.py"


@unittest.skipUnless(BDFS.exists(), "BDFS contract checkout is supplied by the dedicated workflow")
class BDFSArtifactConsumerTests(unittest.TestCase):
    def test_not_produced_manifest_is_rejected(self):
        result = subprocess.run([
            sys.executable, str(SCRIPT),
            "--manifest-schema", str(BDFS / "schemas/userspace-artifact-manifest-v1.schema.json"),
            "--manifest", str(BDFS / "tests/fixtures/userspace-artifact-manifest-not-produced-v1.json"),
            "--profile", str(BDFS / "tests/fixtures/userspace-target-profile-v1.json")
        ], cwd=ROOT, capture_output=True, text=True)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("profile_id does not match", result.stderr)

    def test_fixture_lifecycle_is_not_produced(self):
        manifest = json.loads((BDFS / "tests/fixtures/userspace-artifact-manifest-not-produced-v1.json").read_text())
        self.assertEqual("not-produced", manifest["artifact_state"])
        self.assertNotIn("artifact", manifest)
        self.assertNotIn("provenance", manifest)


if __name__ == "__main__":
    unittest.main()
