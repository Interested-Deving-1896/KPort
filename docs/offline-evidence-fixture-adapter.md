# Offline evidence fixture adapter

Status: **test-only utility; not a production evidence producer**.

`scripts/repository_evidence_fixture.py` builds deterministic repository
evidence envelopes for offline tests. It computes SHA-256 over the exact
fixture metadata bytes supplied by the test and binds that digest into the
subject. It performs no network requests, repository polling, signature
verification, trust-anchor retrieval, timestamp acquisition, or package-index
parsing.

The adapter is intentionally constrained:

- source records and attestation references must use `fixture://`;
- the verifier identity must be exactly `fixture-verifier`;
- evidence IDs must be prefixed with `fixture-`;
- provenance is fixed to `offline-fixture`;
- the output is suitable only for unit tests and contract development.

The fixture verifier's `verification_result: valid` and observation statuses
are test inputs, not cryptographic facts. A passing structural gate over this
envelope proves only that the offline fixture conforms to the expected shape.
It does not establish archive authenticity, trust, package availability,
edition readiness, or permission to install. `install_authorized` remains
false.

A production producer and cryptographic verifier require KDE Neon-authorized
signing policy, independently governed trust anchors, trustworthy time,
attestation authentication, revocation/rollover handling, and exact snapshot
verification. None is implemented by this fixture adapter.
