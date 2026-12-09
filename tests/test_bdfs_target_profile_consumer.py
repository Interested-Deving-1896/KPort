import json
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BDFS=ROOT/"bdfs-contract"
SCHEMA=BDFS/"schemas/userspace-target-profile-v1.schema.json"

@unittest.skipUnless(BDFS.exists(), "BDFS contract checkout is supplied by the dedicated consumer workflow")
class BDFSTargetConsumerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from jsonschema import Draft202012Validator, FormatChecker
        cls.validator=Draft202012Validator(json.loads(SCHEMA.read_text()),format_checker=FormatChecker())

    def test_synthetic_debian_profile_is_valid_but_not_packageable(self):
        p=json.loads((BDFS/"tests/fixtures/userspace-target-profile-v1.json").read_text())
        self.assertEqual([],list(self.validator.iter_errors(p)))
        self.assertEqual("source-available-untested",p["support"]["state"])
        self.assertEqual("metadata-only",p["toolchain"]["strategy"])

    def test_kde_neon_profile_remains_a_distinct_target_identity(self):
        p=json.loads((BDFS/"tests/fixtures/kde-neon-user-target-profile-v1.json").read_text())
        self.assertEqual([],list(self.validator.iter_errors(p)))
        self.assertEqual("kde-neon",p["distribution"])
        self.assertEqual("ubuntu",p["base_distribution"])
        self.assertEqual("noble",p["base_release"])
        self.assertEqual("user",p["edition"])

if __name__=="__main__":
    unittest.main()
