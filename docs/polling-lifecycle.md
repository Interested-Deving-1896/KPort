# KPort polling lifecycle contract

KPort's plan-only catalog consumes the canonical FSA checkpoint vocabulary:
`target_id`, `consecutive_failures`, `last_attempt_at`,
`lease_expires_at`, opaque `cursor`, `paused`, and `read_only=true`.
Hardware, package, toolchain, and upstream-source pollers must not persist
credentials or sensitive payloads in cursors. An expired lease only permits
replanning; it does not authorize execution. KPort remains plan-only until
explicit source opt-in and the relevant authorization/qualification gates pass.
