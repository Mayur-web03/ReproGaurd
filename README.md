# ReproGuard

ReproGuard is a Python ASGI middleware and CLI for capturing redacted crash snapshots and replaying them locally.

## Build phases

1. **Foundation and bundle format** — package layout, versioned bundle schema, safe local bundle I/O, and a demo crash app. *(Complete.)*
2. **Capture** — pure ASGI middleware, bounded request body capture, exception details, and crash bundle persistence. *(Available for early testing in `0.2.0a1`; basic redaction runs before persistence.)*
3. **Redaction and safety** — recursive key and value redaction, verification pass, fail-closed behavior, and user rules.
4. **Replay and CLI** — app loading, ASGI replay, list/show/replay commands, and overrides.
5. **Regression tests and hardening** — pytest generation, adversarial coverage, docs, CI, and measured performance.

## Current state

Phase 1 provides the schema and local storage foundation. Version `0.2.0a1` adds capture middleware and the initial fail-closed redaction path. Replay and CLI commands are not implemented yet.

## Demo app

Install the demo extras with `pip install -e ".[demo]"` and run the example with `uvicorn examples.demo_app.main:app --reload`. A POST to `/orders` with an item missing `qty` triggers the intentional `KeyError` and should create a redacted JSON snapshot under `.reproguard/bundles/`.

This is the first hands-on test checkpoint: `0.2.0a1` (pre-release). Test capture and inspect the generated bundle; wait for a later version before relying on replay or generated regression tests, which are not implemented yet.

Treat captured bundles as sensitive artifacts even when redaction is enabled. Redaction is best-effort and the project does not capture environment variables.
