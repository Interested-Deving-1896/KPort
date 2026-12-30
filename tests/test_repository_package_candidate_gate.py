"""Adversarial tests for KPort package candidate qualification."""
import unittest
from scripts.package_candidate_gate import qualify_package_candidate

REPO = {"endpoint_identity":"https://archive.neon.kde.org","source_origin":"https://archive.neon.kde.org","suite":"noble","component":"main","architecture":"amd64","metadata_digest":"sha256:"+"a"*64,"snapshot_identity":"neon-noble-s1"}


def fixture():
    return {"repository":dict(REPO),"name":"plasma-desktop","version":"1:6.5.0","architecture":"amd64","package_digest":"sha256:"+"c"*64,"index_evidence_id":"evidence-index-1","record_status":"present","index_evidence_qualified":True,"dependency_closure_status":"complete","dependency_closure":[{"name":"plasma-workspace","version":"1:6.5.0","architecture":"amd64","package_digest":"sha256:"+"d"*64}]}


class PackageCandidateGateTests(unittest.TestCase):
    def check(self,item,repo=REPO): return qualify_package_candidate(item,expected_repository=repo)
    def test_exact_candidate_qualifies_without_install_authority(self):
        r=self.check(fixture()); self.assertTrue(r["qualified"]); self.assertFalse(r["install_authorized"]); self.assertEqual(r["dependency_count"],1)
    def test_wrong_repository_snapshot_fails(self):
        x=fixture(); x["repository"]["snapshot_identity"]="other"; self.assertFalse(self.check(x)["qualified"])
    def test_wrong_architecture_fails(self):
        x=fixture(); x["architecture"]="arm64"; self.assertFalse(self.check(x)["qualified"])
    def test_unqualified_index_fails(self):
        x=fixture(); x["index_evidence_qualified"]=False; self.assertFalse(self.check(x)["qualified"])
    def test_missing_package_record_fails(self):
        x=fixture(); x["record_status"]="unknown"; self.assertFalse(self.check(x)["qualified"])
    def test_incomplete_closure_fails(self):
        x=fixture(); x["dependency_closure_status"]="partial"; self.assertFalse(self.check(x)["qualified"])
    def test_cross_architecture_dependency_fails(self):
        x=fixture(); x["dependency_closure"][0]["architecture"]="arm64"; self.assertFalse(self.check(x)["qualified"])
    def test_missing_dependency_digest_fails(self):
        x=fixture(); x["dependency_closure"][0]["package_digest"]=""; self.assertFalse(self.check(x)["qualified"])
    def test_non_hex_dependency_digest_fails(self):
        x=fixture(); x["dependency_closure"][0]["package_digest"]="sha256:"+"g"*64; self.assertFalse(self.check(x)["qualified"])
    def test_wrong_length_dependency_digest_fails(self):
        x=fixture(); x["dependency_closure"][0]["package_digest"]="sha256:"+"d"*63; self.assertFalse(self.check(x)["qualified"])
    def test_non_hex_candidate_digest_fails(self):
        x=fixture(); x["package_digest"]="sha256:"+"z"*64; self.assertFalse(self.check(x)["qualified"])
    def test_duplicate_dependency_fails(self):
        x=fixture(); x["dependency_closure"].append(dict(x["dependency_closure"][0])); self.assertFalse(self.check(x)["qualified"])
    def test_incomplete_expected_binding_fails(self):
        self.assertFalse(self.check(fixture(),{"architecture":"amd64"})["qualified"])
    def test_non_object_fails(self): self.assertFalse(self.check([])["qualified"])


if __name__ == "__main__": unittest.main()
