import unittest
from integrations.arre.kport_adapter import RecallAdapterError, package_scope, recall_package_context

NOW = "2026-12-09T12:00:00Z"
SCOPE = package_scope("owner/kport", "qt6-base", "amd64", "x86-64-v3", "guest:neon-dev")


def record(**overrides):
    value = {
        "id": "decision-1",
        "scope": SCOPE,
        "kind": "decision",
        "content": "Use the tested Qt build options.",
        "classification": "internal",
        "provenance": {"source": "https://example.invalid/build/42", "observed_at": "2026-12-09T11:00:00Z", "commit": "abc123"},
        "tags": ["package-build"],
    }
    value.update(overrides)
    return value


def recall(rows, **scope):
    defaults = dict(repository="owner/kport", package="qt6-base", architecture="amd64", profile="x86-64-v3", guest="guest:neon-dev", now=NOW)
    defaults.update(scope)
    return recall_package_context(rows, **defaults)


class KPortRecallTests(unittest.TestCase):
    def test_exact_package_arch_profile_guest_scope(self):
        self.assertEqual(len(recall([record()])), 1)

    def test_architecture_mismatch_is_not_recalled(self):
        self.assertEqual(recall([record()], architecture="arm64"), [])

    def test_guest_mismatch_is_not_recalled(self):
        self.assertEqual(recall([record()], guest="guest:other"), [])

    def test_hardware_evidence_is_marked_stale(self):
        stale = record(id="hw-1", kind="fact", tags=["hardware"], provenance={"source": "kport-detect fixture", "observed_at": "2026-12-07T00:00:00Z"})
        result = recall([stale])[0]
        self.assertTrue(result["stale"])

    def test_fresh_hardware_evidence_is_not_stale(self):
        fresh = record(id="hw-2", kind="fact", tags=["hardware"])
        self.assertFalse(recall([fresh])[0]["stale"])

    def test_future_observation_timestamp_fails_closed(self):
        future = record(
            provenance={"source": "fixture", "observed_at": "2027-01-01T00:00:00Z"}
        )
        with self.assertRaisesRegex(RecallAdapterError, "cannot be in the future"):
            recall([future])

    def test_boolean_freshness_window_is_rejected(self):
        with self.assertRaisesRegex(RecallAdapterError, "max_age_seconds"):
            recall([record()], max_age_seconds=True)

    def test_missing_observation_timestamp_fails_closed(self):
        bad = record(provenance={"source": "fixture"})
        with self.assertRaisesRegex(RecallAdapterError, "observed_at"):
            recall([bad])

    def test_duplicate_conflict_fails_closed(self):
        with self.assertRaisesRegex(RecallAdapterError, "conflicting"):
            recall([record(), record(content="conflict")])

    def test_versioned_record_requires_exact_typed_package_scope(self):
        versioned = record(schema_version="arre.record.v1", revision=1,
            owner={"principal": "user:fixture"},
            scope_dimensions={"repository": "owner/kport", "package": "qt6-base", "architecture": "amd64", "profile": "x86-64-v3", "guest": "guest:neon-dev"},
            retention={"policy": "explicit", "consent_recorded_at": NOW},
            lifecycle="active", references=[], quality={})
        self.assertEqual(len(recall([versioned])), 1)
        mismatched = dict(versioned, scope_dimensions=dict(versioned["scope_dimensions"], guest="guest:other"))
        with self.assertRaisesRegex(RecallAdapterError, "typed scope"):
            recall([mismatched])

    def test_versioned_non_active_record_is_not_recalled(self):
        versioned = record(schema_version="arre.record.v1", revision=1,
            owner={"principal": "user:fixture"},
            scope_dimensions={"repository": "owner/kport", "package": "qt6-base", "architecture": "amd64", "profile": "x86-64-v3", "guest": "guest:neon-dev"},
            retention={"policy": "explicit", "consent_recorded_at": NOW},
            lifecycle="expired", references=[], quality={})
        self.assertEqual(recall([versioned]), [])

    def test_empty_guest_scope_rejected(self):
        with self.assertRaises(RecallAdapterError):
            package_scope("owner/kport", "qt6-base", "amd64", "x86-64-v3", "")


if __name__ == "__main__":
    unittest.main()

