import unittest

from scripts.kport.alpine_apk_index import APKIndexError, parse_apkindex


class AlpineAPKIndexTests(unittest.TestCase):
    def test_parses_distinct_alpine_package_identity_and_metadata(self):
        records = parse_apkindex(
            "P:demo\nV:1.2-r0\nA:x86_64\nT:Example package\n"
            "D:musl so:libc.musl-x86_64.so.1\np:demo-virtual=1.2\n"
            "C:Q1example\n"
        )
        self.assertEqual(len(records), 1)
        record = records[0]
        self.assertEqual(record["package_format"], "alpine-apk")
        self.assertEqual(record["package_ecosystem"], "alpine")
        self.assertEqual(record["name"], "demo")
        self.assertEqual(record["version"], "1.2-r0")
        self.assertEqual(record["architecture"], "x86_64")
        self.assertEqual(record["depends"], ["musl", "so:libc.musl-x86_64.so.1"])
        self.assertEqual(record["provides"], ["demo-virtual=1.2"])
        self.assertEqual(record["signature_status"], "not-checked")
        self.assertEqual(record["repository_trust"], "unverified")

    def test_parses_multiple_records(self):
        records = parse_apkindex(
            "P:first\nV:1-r0\nA:x86_64\n\n"
            "P:second\nV:2-r1\nA:aarch64\n"
        )
        self.assertEqual([item["name"] for item in records], ["first", "second"])

    def test_rejects_missing_required_field(self):
        with self.assertRaisesRegex(APKIndexError, "missing required"):
            parse_apkindex("P:demo\nV:1-r0\n")

    def test_rejects_duplicate_field(self):
        with self.assertRaisesRegex(APKIndexError, "duplicate field"):
            parse_apkindex("P:demo\nP:other\nV:1-r0\nA:x86_64\n")

    def test_rejects_duplicate_package_identity(self):
        with self.assertRaisesRegex(APKIndexError, "duplicate package identity"):
            parse_apkindex(
                "P:demo\nV:1-r0\nA:x86_64\n\n"
                "P:demo\nV:1-r0\nA:x86_64\n"
            )

    def test_rejects_malformed_lines(self):
        with self.assertRaisesRegex(APKIndexError, "malformed"):
            parse_apkindex("P:demo\nnot-a-field\nV:1-r0\nA:x86_64\n")

    def test_rejects_unsafe_package_name(self):
        with self.assertRaisesRegex(APKIndexError, "invalid package name"):
            parse_apkindex("P:../demo\nV:1-r0\nA:x86_64\n")

    def test_rejects_empty_index(self):
        with self.assertRaisesRegex(APKIndexError, "no package records"):
            parse_apkindex("\n")

    def test_never_claims_signature_or_repository_trust(self):
        record = parse_apkindex("P:demo\nV:1-r0\nA:x86_64\n")[0]
        self.assertEqual(record["signature_status"], "not-checked")
        self.assertEqual(record["repository_trust"], "unverified")


if __name__ == "__main__":
    unittest.main()
