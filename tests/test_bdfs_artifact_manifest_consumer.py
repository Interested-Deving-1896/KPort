import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BDFS = ROOT / "bdfs-contract"
SCRIPT = ROOT / "scripts/validate-bdfs-artifact-manifest.py"


@unittest.skipUnless(BDFS.exists(), "BDFS contract checkout is supplied by the dedicated workflow")
class BDFSArtifactConsumerTests(unittest.TestCase):
    def test_not_produced_manifest_is_rejected_after_profile_binding(self):
        profile_path = BDFS / "tests/fixtures/userspace-target-profile-v1.json"
        profile = json.loads(profile_path.read_text(encoding="utf-8"))
        manifest = json.loads(
            (BDFS / "tests/fixtures/userspace-artifact-manifest-not-produced-v1.json").read_text(encoding="utf-8")
        )
        manifest["profile"]["profile_id"] = profile["profile_id"]
        manifest["profile"]["schema_version"] = profile["schema_version"]
        manifest["profile"]["sha256"] = hashlib.sha256(profile_path.read_bytes()).hexdigest()

        with tempfile.TemporaryDirectory() as directory:
            manifest_path = Path(directory) / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--manifest-schema",
                    str(BDFS / "schemas/userspace-artifact-manifest-v1.schema.json"),
                    "--manifest",
                    str(manifest_path),
                    "--profile",
                    str(profile_path),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )

        self.assertEqual(3, result.returncode, result.stderr)
        self.assertIn("artifact state is not-produced", result.stderr)

    def test_fixture_lifecycle_is_not_produced(self):
        manifest = json.loads(
            (BDFS / "tests/fixtures/userspace-artifact-manifest-not-produced-v1.json").read_text(encoding="utf-8")
        )
        self.assertEqual("not-produced", manifest["artifact_state"])
        self.assertNotIn("artifact", manifest)
        self.assertNotIn("provenance", manifest)


if __name__ == "__main__":
    unittest.main()
