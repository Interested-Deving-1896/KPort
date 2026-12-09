# KPort Agnostic Polling Engine

KPort consumes APE for read-only observation planning across hardware
capabilities, package repository metadata, toolchain compatibility metadata,
and upstream source state.

Run:

```sh
python3 scripts/kport/kport-polling-plan.py
python3 -m unittest discover -s tests -p 'test_kport_polling_plan.py' -v
```

All configured sources are disabled by default. The tool emits a deterministic
plan only; it does not contact repositories, inspect hardware, install packages,
change build flags, or mutate host state. Enabling future adapters requires
explicit source opt-in, bounded requests, provenance, and the existing KPort
qualification and authorization controls.
