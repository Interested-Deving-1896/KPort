# BDFS userspace target-profile consumer

KPort consumes the BDFS target-profile contract; it does not own or reproduce BDFS userspace/rootfs builders.

The consumer workflow checks out exact BDFS contract revision `bc839399ad6fa1a05321cb35d14aaa98cb72e589`, the same revision used by KDE Neon Editions' target-profile and artifact-manifest consumers. It validates the synthetic Debian and KDE Neon profiles against BDFS's Draft 2020-12 schema and verifies that metadata-only fixtures remain blocked from package planning.

A valid profile is not a package artifact, package identity, dependency closure or transaction authorization. KPort retains ownership of package backend semantics. The artifact-manifest consumer is a separate fail-closed metadata gate; even an available manifest is not proof that artifact bytes, provenance, or target compatibility have been independently verified. The tests do not build, install, publish or transact packages.
