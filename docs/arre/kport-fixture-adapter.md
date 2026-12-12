# KPort ARRE fixture adapter

The prototype in `integrations/arre/kport_adapter.py` is a read-only consumer
of UAAPI-shaped ARRE records. It maps package/build decisions to an exact
repository + package + architecture + hardware-profile + guest scope. It does
not execute KPort hardware detection, read `hardware.conf`, inspect host files,
or infer guest identity.

Records must carry a stable ID, kind, content, provenance source and an
ISO-8601 `provenance.observed_at` timestamp. Hardware observations are
identified by the explicit `hardware` tag; observations older than the caller's
freshness window are returned with `stale: true`, not silently treated as
current. Future-dated observations and boolean freshness windows are rejected
rather than treated as fresh evidence. Architecture, profile or guest mismatches are excluded by exact scope.

## Verification

Run `python3 -m unittest discover -s tests/arre -p 'test_*.py' -v`.

This is not a persistent memory store, package-manager hook, automatic
hardware-ingestion path, or operational ARRE registration. The draft [UAAPI
ARRE v1 consumer contract](https://github.com/Interested-Deving-1896/unified-agnostic-api/blob/feat/agnostic-recall-remembrance-engine/docs/arre-v1-consumer-contract.md)
now specifies the operation envelope and capability-negotiation rules, but it
has not been accepted as a release contract. This fixture mapper does not yet
invoke that interface; runtime integration must wait for contract acceptance,
a supported UAAPI read capability, and explicit authorization wiring.


## Versioned record handling

For `arre.record.v1` records, the mapper requires revision and owner metadata, retention consent metadata, and typed scope dimensions matching the requested repository, package, architecture, hardware profile and guest exactly. Non-active lifecycle records are excluded. The adapter remains a fixture consumer and does not implement the full UAAPI schema validator or persistent recall storage.
