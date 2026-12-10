import unittest
from scripts.agnostic_handoff_compat import evaluate

class KPortHandoffCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.envelope={"schema_id":"org.openos.agnostic-handoff","schema_version":"1.0.0",
          "requirements":{"architecture":"x86_64","os_family":"linux","minimum_consumer_version":"1.2",
          "kernel_release":"6.12.4","kernel_abi":"abi-abc","hardware_capabilities":["iommu"],
          "firmware_constraints":["uefi-secure-boot"],"capabilities":["artifact.read"]}}
        self.profile={"architecture":"x86_64","os_family":"linux","consumer_version":"1.3.0",
          "kernel_release":"6.12.4","kernel_abi":"abi-abc","firmware_constraints":["uefi-secure-boot"],
          "detected_hardware_capabilities":["iommu"],"verified_hardware_capabilities":["iommu"],
          "capabilities":["artifact.read"]}
    def test_compatible_profile(self):
        self.assertTrue(evaluate(self.envelope,self.profile)["compatible"])
    def test_detected_but_unverified_is_rejected(self):
        self.profile["verified_hardware_capabilities"]=[]
        result=evaluate(self.envelope,self.profile)
        self.assertFalse(result["compatible"])
        self.assertTrue(result["checks"][6]["detected"])
        self.assertFalse(result["checks"][6]["verified"])
    def test_kernel_abi_mismatch_rejected(self):
        self.profile["kernel_abi"]="different"
        self.assertFalse(evaluate(self.envelope,self.profile)["compatible"])
    def test_unknown_firmware_rejected(self):
        self.profile["firmware_constraints"]=[]
        self.assertFalse(evaluate(self.envelope,self.profile)["compatible"])
    def test_missing_architecture_fails_closed(self):
        self.profile.pop("architecture")
        self.assertFalse(evaluate(self.envelope,self.profile)["compatible"])
    def test_unsupported_schema_rejected(self):
        self.envelope["schema_version"]="2.0.0"
        with self.assertRaises(ValueError): evaluate(self.envelope,self.profile)

if __name__=="__main__": unittest.main()
