# Trusted repository evidence producer interface

Status: **normative integration contract; no live producer is implemented by this document**.

## Purpose

Define the boundary between untrusted repository observations and the existing repository-evidence envelope validator. A producer collects facts; a verifier establishes authenticity; the envelope validator checks binding and policy assertions. These are separate responsibilities and must not be collapsed into a single "healthy" boolean.

## Producer output

A producer MUST emit one immutable evidence envelope per exact repository subject and architecture, conforming to `schemas/repository-evidence-envelope-v1.schema.json`. It MUST bind:

- canonical endpoint identity and repository origin;
- suite, component, and architecture;
- digest of the exact authenticated metadata bytes;
- immutable snapshot identity;
- observation time, transport/HTTP result, metadata/signature status, and snapshot-coherence status;
- producer identity/version and source-record/collection provenance;
- verifier identity, trust-policy ID, trust-anchor digest, attestation reference, verification time, and expiry.

The producer MUST NOT infer package absence from a failed transport, stale cache, incomplete index, or unqualified metadata. Package candidates and dependency closure remain separate evidence subjects.

## Verification boundary

A verifier MUST use an explicitly supplied trust policy and trust-anchor set obtained through an independently governed channel. It MUST verify the repository's signed metadata and the hashes/sizes of the exact metadata/index objects it consumes, then attest to the exact subject digest and snapshot. Trust anchors MUST be read-only inputs; this interface does not install, rotate, or modify system keys.

Verifier identity allowlists and trust-policy revisions MUST be governed independently of producer configuration. Empty or unknown allowlists fail closed. Revocation, expiry, policy changes, and key rollover invalidate evidence until a new attestation is produced.

The current envelope validator performs structural and binding checks only. It does **not** implement these cryptographic operations, establish trustworthy time, or authenticate an attestation reference. The validator requires the caller to supply an independently trusted, timezone-aware current-time value; it does not fall back to the host clock. A caller that cannot establish trusted time must receive an unqualified result.

## Consumer requirements

KPort consumers MUST:
1. validate the envelope against the complete expected subject;
2. reject unknown, stale, future-dated, expired, revoked, or mismatched evidence;
3. preserve the evidence ID and provenance in package discovery results;
4. require separate exact package-candidate and complete dependency-closure evidence;
5. keep `install_authorized: false` until a separately designed and governed transaction authorization system exists.

A healthy repository observation is not package availability, package installability, or permission to mutate a system.

## Failure semantics

Transport failure, HTTP failure, invalid/unknown signature, metadata digest mismatch, incomplete/mixed snapshot, stale evidence, verifier rejection, and trust-policy mismatch are distinct failure classes. None may be downgraded to "package not found" or silently replaced with an arbitrary mirror.

## Explicit non-goals

This contract does not implement network polling, cryptographic verification, trust-anchor distribution, verifier allowlist management, package-index parsing, dependency solving, mirror failover, APT source/key mutation, package transactions, or release authorization. KDE Neon remains authoritative for its archive/signing policy; BDFS owns userspace/root-tree construction; FSA may coordinate provider-neutral evidence without duplicating a trust registry or scheduler.
