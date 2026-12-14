# KPort Discover read-only adapter

**Status: first unprivileged protocol implementation; not a Discover plugin or privileged service.**

The scripts/kport/discover-read-api.py process uses JSON Lines: one request per input line and one response per line. Run it as the ordinary desktop user with KPORT_DB_DIR set to the existing KPort database directory.

Supported requests:
- GetCapabilities: no parameters.
- SearchPackages: optional query (maximum 256 characters), category, page_size (1–100), and page_token.
- GetPackage: package_id in category/name form.
- GetUpdates: optional page_size and page_token; returns an empty page because no verified update source exists.
- GetRepositoryState: optional repository_id, defaulting to kport-local-index.

The request envelope requires protocol_version 1.0, a non-empty request_id, and a method. Unknown fields and methods fail closed. Page tokens are opaque and bound to the SHA-256 digest of the exact index bytes; an index change invalidates an old token.

The adapter reads only index.json and the installed directory markers. The index is bounded to 16 MiB and must be a regular non-symlink file containing a JSON array with validated package names, categories, versions, and descriptions. Request lines are bounded to 64 KiB. Duplicate JSON object keys and non-finite JSON values are rejected.

Index records contain local pacscript paths. Those paths are never returned, opened, or executed. The adapter does not parse pacscripts for optional metadata; fields absent from the index remain absent. Provenance identifies the local KPort index, and trust is always unknown. The SHA-256 metadata revision identifies the exact local index snapshot; it is not a signature or authenticity claim.

No install, update, remove, upgrade, arbitrary command, APT mutation, repository refresh, or host modification method is exposed. This is a protocol prototype, not a D-Bus service, Discover backend plugin, or package ready for KDE Neon edition enablement.

The focused test suite validates all five read methods against the response JSON Schema and covers pagination, stale tokens, malformed indexes, missing database state, symlinked installed markers, hostile pacscript non-execution, unknown methods, and extra request fields.
