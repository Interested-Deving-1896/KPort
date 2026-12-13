import json
import unittest
from pathlib import Path


class SharedPollingFixtureTests(unittest.TestCase):
    def test_shared_checkpoint_fixture_catalog_is_complete_and_read_only(self):
        fixture = json.loads((Path(__file__).parent / "fixtures/agnostic-polling-checkpoints-v1.json").read_text())
        self.assertEqual(fixture["schema"], "agnostic-polling-checkpoint-fixtures/v1")
        self.assertEqual(fixture["contract"], "agnostic-polling-checkpoint/v1")
        self.assertEqual(fixture["observation_contract"], "agnostic-polling-observation/v1")
        self.assertEqual({case["expected"] for case in fixture["cases"]}, {"due", "paused", "in_progress", "exhausted", "waiting"})
        self.assertTrue(all(case["checkpoint"]["schema"] == fixture["contract"] for case in fixture["cases"]))
        self.assertTrue(all(case["checkpoint"]["read_only"] is True for case in fixture["cases"]))
        self.assertTrue(all(case["checkpoint"]["schema"] == fixture["contract"] for case in fixture["invalid_cases"]))
        self.assertEqual({case["name"] for case in fixture["invalid_cases"]}, {"negative-failures", "empty-target", "write-enabled", "non-string-cursor"})


if __name__ == "__main__":
    unittest.main()
