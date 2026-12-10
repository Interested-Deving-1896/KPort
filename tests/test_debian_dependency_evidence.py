import unittest
from scripts.kport.debian_dependency_evidence import ControlParseError, parse_control, parse_dependency_field

class DependencyEvidenceTests(unittest.TestCase):
    def test_version_qualifier_arch_alternatives(self):
        groups = parse_dependency_field("python3:any (>= 3.11), libfoo-dev [amd64 arm64] | libfoo-compat (<< 2.0)")
        self.assertEqual(groups[0]["alternatives"][0]["qualifier"], "any")
        self.assertEqual(groups[0]["alternatives"][0]["version_constraint"], {"operator": ">=", "version": "3.11"})
        self.assertEqual(groups[1]["resolution"], "unresolved")
        self.assertEqual(groups[1]["alternatives"][0]["architecture_restrictions"], ["amd64", "arm64"])
        self.assertEqual(groups[1]["alternatives"][1]["version_constraint"], {"operator": "<<", "version": "2.0"})
    def test_epoch_revision_tilde(self):
        atom = parse_dependency_field("pkg (>= 2:1.4.0~rc1-3)")[0]["alternatives"][0]
        self.assertEqual(atom["version_constraint"]["version"], "2:1.4.0~rc1-3")
    def test_build_profiles(self):
        atom = parse_dependency_field("pkg <!nocheck> <stage1>")[0]["alternatives"][0]
        self.assertEqual(atom["build_profiles"], [["!nocheck"], ["stage1"]])
    def test_control_stanzas_and_substitution(self):
        sample = "Source: sample\nBuild-Depends: debhelper-compat (= 13),\n pkg-a | pkg-b\n\nPackage: sample-bin\nDepends: ${shlibs:Depends}, libc6 (>= 2.34)\n"
        result = parse_control(sample)
        source = result["stanzas"][0]["fields"]["build-depends"]
        binary = result["stanzas"][1]["fields"]["depends"]
        self.assertEqual(source[0]["alternatives"][0]["version_constraint"], {"operator": "=", "version": "13"})
        self.assertTrue(binary[0]["alternatives"][0]["substitution_variable"])
        self.assertEqual(binary[1]["alternatives"][0]["package"], "libc6")
    def test_rejects_unbalanced_expression(self):
        with self.assertRaises(ControlParseError): parse_dependency_field("pkg (>= 1.0")
    def test_rejects_unknown_suffix(self):
        with self.assertRaises(ControlParseError): parse_dependency_field("pkg garbage")

if __name__ == "__main__":
    unittest.main()
