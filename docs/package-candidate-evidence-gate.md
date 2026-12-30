# KPort exact package candidate evidence gate

The package candidate gate consumes a caller-produced package assertion. It binds the candidate to the complete repository evidence subject (endpoint, origin, suite, component, architecture, metadata digest, immutable snapshot), then requires exact package name/version/architecture/digest, a qualified index evidence ID, and a declared complete dependency closure.

Every dependency must have exact name, version, architecture, and SHA-256 digest; cross-architecture and duplicate identities fail closed. This is a structural qualification gate only: it does not fetch package indexes or artifacts, verify cryptographic signatures or hashes, resolve dependencies, execute package scripts, or authorize installation/upgrades. The output always sets install_authorized=false.

A trusted evidence producer must establish package-record presence, index qualification, artifact digests, and dependency closure independently. No mirror selection, APT source/key mutation, package transaction, or release behavior is introduced.
