"""Offline tests for the KPort MicroG package-set contract."""
import importlib.util, tempfile, unittest
from pathlib import Path
SCRIPT=Path(__file__).with_name("validate-package-set.py")
SPEC=importlib.util.spec_from_file_location("validate_package_set",SCRIPT)
MODULE=importlib.util.module_from_spec(SPEC); assert SPEC and SPEC.loader; SPEC.loader.exec_module(MODULE)
def example():
 return {"schema_version":"1.0","package_set_id":"microg-lineage-arm64-example","target_id":"lineage-arm64-example","bdfs_namespace":"var/lib/bdfs/namespaces/microg/lineage-arm64-example","android_api_level":35,"abi":"arm64-v8a","adapter_state":"contract-only","packages":[]}
class PackageSetTests(unittest.TestCase):
 def test_empty_contract_only_manifest_is_valid(self): self.assertEqual(MODULE.validate(example()),[])
 def test_rejects_unverified_package(self):
  data=example(); data["packages"]=[{"package_id":"gmscore","package_name":"org.microg.gms","version":"1","apk_path":"artifacts/GmsCore.apk","sha256":"a"*64,"signing_certificate_sha256":"b"*64,"source_commit":"c"*40,"bdfs_artifact_ref":"bdfs://microg/gmscore","qualification":"unverified"}]
  self.assertTrue(any("not verified" in error for error in MODULE.validate(data)))
 def test_rejects_path_traversal(self):
  data=example(); data["packages"]=[{"package_id":"gmscore","package_name":"org.microg.gms","version":"1","apk_path":"../GmsCore.apk","sha256":"a"*64,"signing_certificate_sha256":"b"*64,"source_commit":"c"*40,"bdfs_artifact_ref":"bdfs://microg/gmscore","qualification":"verified"}]
  self.assertTrue(any("safe relative" in error for error in MODULE.validate(data)))
 def test_ready_requires_package(self):
  data=example(); data["adapter_state"]="ready-for-verified-artifacts"
  self.assertTrue(any("requires at least one" in error for error in MODULE.validate(data)))
if __name__=="__main__": unittest.main()
