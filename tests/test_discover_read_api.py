import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / "scripts/kport/discover-read-api.py"
SCHEMA = ROOT / "docs/integrations/schemas/discover-read-api-v1.schema.json"

class DiscoverReadApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        cls.validator = Draft202012Validator(schema, format_checker=FormatChecker())

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "db"
        self.db.mkdir()
        (self.db / "index.json").write_text(json.dumps([
            {"n":"alpha","v":"1.2","d":"Alpha package","c":"apps","p":"/private/alpha.pacscript"},
            {"n":"beta","v":"2.0","d":"Beta framework","c":"frameworks","p":"/private/beta.pacscript"}]), encoding="utf-8")
        self.env = os.environ.copy()
        self.env["KPORT_DB_DIR"] = str(self.db)

    def tearDown(self):
        self.temp.cleanup()

    def req(self, method, params=None, request_id="test"):
        value = {"protocol_version":"1.0","request_id":request_id,"method":method}
        if params is not None: value["params"] = params
        return value

    def invoke(self, requests):
        data = b"".join(json.dumps(r).encode() + b"\n" for r in requests)
        result = subprocess.run([sys.executable, str(ADAPTER)], input=data, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, env=self.env, check=True)
        return [json.loads(line) for line in result.stdout.splitlines()]

    def assert_valid(self, response):
        errors = list(self.validator.iter_errors(response))
        self.assertEqual([], errors, [e.message for e in errors])

    def test_all_five_read_methods_match_schema(self):
        responses = self.invoke([self.req("GetCapabilities"), self.req("SearchPackages", {"query":"alpha"}),
            self.req("GetPackage", {"package_id":"apps/alpha"}), self.req("GetUpdates"),
            self.req("GetRepositoryState")])
        self.assertEqual(5, len(responses))
        for response in responses: self.assert_valid(response)
        self.assertEqual("unknown", responses[2]["result"]["provenance"]["trust"])
        self.assertNotIn("/private", json.dumps(responses[2]))
        self.assertEqual([], responses[3]["result"]["packages"])

    def test_pagination_token_invalidated_by_index_change(self):
        first = self.invoke([self.req("SearchPackages", {"page_size":1})])[0]
        token = first["result"]["next_page_token"]
        self.assertIsNotNone(token)
        second = self.invoke([self.req("SearchPackages", {"page_size":1,"page_token":token})])[0]
        self.assert_valid(second)
        self.assertEqual("frameworks/beta", second["result"]["packages"][0]["package_id"])
        with (self.db / "index.json").open("a") as handle: handle.write(" ")
        stale = self.invoke([self.req("SearchPackages", {"page_size":1,"page_token":token})])[0]
        self.assert_valid(stale)
        self.assertEqual("INVALID_PAGE_TOKEN", stale["error"]["code"])

    def test_installed_state_does_not_follow_symlink(self):
        installed = self.db / "installed"
        installed.mkdir()
        (installed / "alpha").mkdir()
        (installed / "beta").symlink_to(self.db / "index.json")
        response = self.invoke([self.req("GetPackage", {"package_id":"apps/alpha"})])[0]
        self.assertTrue(response["result"]["installed"])
        response = self.invoke([self.req("GetPackage", {"package_id":"frameworks/beta"})])[0]
        self.assertFalse(response["result"]["installed"])

    def test_hostile_pacscript_is_never_executed_or_read(self):
        marker = Path(self.temp.name) / "executed"
        (self.db / "hostile.pacscript").write_text("touch " + str(marker), encoding="utf-8")
        response = self.invoke([self.req("SearchPackages", {"query":"alpha"})])[0]
        self.assert_valid(response)
        self.assertFalse(marker.exists())

    def test_malformed_index_fails_closed(self):
        (self.db / "index.json").write_text('{"not":"an array"}', encoding="utf-8")
        response = self.invoke([self.req("SearchPackages")])[0]
        self.assert_valid(response)
        self.assertEqual("INVALID_DATABASE", response["error"]["code"])

    def test_unknown_method_and_extra_parameter_rejected(self):
        responses = self.invoke([self.req("InstallPackage", {"package_id":"apps/alpha"}),
                                 self.req("SearchPackages", {"query":"alpha","shell":"id"}, "test2")])
        for response in responses:
            self.assert_valid(response)
            self.assertIn("error", response)

    def test_oversized_line_is_bounded_and_next_request_is_processed(self):
        valid = json.dumps(self.req("GetCapabilities")).encode() + b"\n"
        payload = b"x" * (64 * 1024 + 1) + b"\n" + valid
        result = subprocess.run([sys.executable, str(ADAPTER)], input=payload, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, env=self.env, check=True)
        responses = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual("REQUEST_TOO_LARGE", responses[0]["error"]["code"])
        self.assert_valid(responses[0])
        self.assert_valid(responses[1])
        self.assertEqual("GetCapabilities", responses[1]["method"])

    def test_missing_index_is_reported_without_mutation(self):
        (self.db / "index.json").unlink()
        response = self.invoke([self.req("GetRepositoryState")])[0]
        self.assert_valid(response)
        self.assertFalse(response["result"]["enabled"])
        self.assertEqual("unknown", response["result"]["trust"])

if __name__ == "__main__":
    unittest.main()
