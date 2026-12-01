# Kernel target profile fixtures

The versioned JSON Schema lives at `schemas/kernel-target-profile.schema.json` (schema version `1.0.0`). Fixtures in this directory are planning-only examples for x86_64, i386, ARM64 and RISC-V 64-bit.

These fixtures intentionally do not assert that a kernel is built, bootable, installed, or supported on hardware. Build-host and target-platform records are independent; a cross-build fixture may legitimately have different architectures.

Run the dependency-free contract checks from the repository root:

```sh
python -m unittest discover -s tests -p 'test_*.py' -v
```

The schema is the interchange contract. The tests currently enforce safety-critical fixture invariants and fail-closed evidence semantics; they are not a replacement for a standards-compliant JSON Schema validator or LKF/BDFS integration tests.
