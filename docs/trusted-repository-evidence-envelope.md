# Trusted repository evidence envelope

Status: **contract and offline structural gate only**. This is not a live monitor or cryptographic verifier.

The envelope binds one observation to an immutable endpoint, origin, suite, component, architecture, metadata digest, and snapshot identity. A separate verifier attestation names the verifier, trust-policy identifier, trust-anchor digest, attestation reference, verification time, and expiry. Provenance records identify the source record and collection method.

## Fail-closed rules

- A verifier is trusted only when its exact identity is supplied through a separately governed allowlist. The default allowlist is empty; therefore nothing qualifies by default.
- The caller must authenticate the attestation and trust-anchor digest out of band. The validator checks structure and identity only; it does not verify cryptographic signatures or compute hashes.
- Every expected subject binding must match exactly. Evidence cannot be reused across architectures, suites, components, origins, endpoints, or snapshots.
- Evidence must be fresh, not future-dated, and covered by a currently valid verifier attestation.
- Transport, metadata authenticity, signature validity, and snapshot coherence must all qualify.
- A qualified envelope is evidence only. It never authorizes installation, upgrade, APT source changes, mirror failover, or package transactions.

## Integration boundary

KPort package discovery may consume a qualified envelope as a prerequisite for displaying repository/package availability. Exact package identity/version/architecture and dependency closure remain separate checks. KDE Neon remains authoritative for archive/signing policy; BDFS owns userspace/root-tree construction; FSA may coordinate evidence but must not duplicate a scheduler or trust registry.

No live network probes, package operations, signing-key changes, mirror promotion, or release actions are performed by this change.
