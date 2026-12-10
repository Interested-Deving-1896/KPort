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
current. Architecture, profile or guest mismatches are excluded by exact scope.

## Verification

Run `python3 -m unittest discover -s tests/arre -p 'test_*.py' -v`.

This is not a persistent memory store, package-manager hook, automatic
hardware-ingestion path, or operational ARRE registration. Writes, expiry,
forget and authorization remain owned by UAAPI and require a future versioned
consumer interface before runtime integration.
