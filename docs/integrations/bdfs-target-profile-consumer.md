# BDFS userspace target-profile consumer

KPort consumes the BDFS target-profile contract; it does not own or reproduce BDFS userspace/rootfs builders.

The consumer workflow checks out the exact BDFS contract revision `94c6f8e810a2c6731e8f91662789094577621e53`, validates the synthetic Debian and KDE Neon profiles against BDFS's Draft 2020-12 schema, and verifies that the metadata-only fixtures remain blocked from package planning.

A valid profile is not a package artifact, package identity, dependency closure or transaction authorization. KPort retains ownership of package backend semantics. A future BDFS artifact manifest and verified artifact digest are required before an artifact-to-package validation path can be claimed. The test does not build, install, publish or transact packages.
