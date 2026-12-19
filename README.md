# ReproGuard

ReproGuard is a Python ASGI middleware and CLI for capturing redacted crash snapshots and replaying them locally.

## Build phases

1. **Capture foundation** — versioned bundles, ASGI middleware, bounded body capture, exception preservation, and demo app. *(Phase 1 complete in `0.9.0a2`.)*
2. **Redaction and safety** — recursive redaction, secret patterns, user rules, independent verification, fail-closed writes, and adversarial cases. *(Phase 2 complete in `0.10.0a1`; 33 tests pass and `redact.py` has 96% coverage.)*
3. **Replay and CLI** — app loading, ASGI replay, list/show/replay/verify/prune commands, overrides, and pytest generation. *(Phase 3 hardened in `0.11.0a1`; `0.11.0a3` tests app loading independently of checkout layout.)*
4. **Release readiness** — security and contribution guidance, typed package checks, wheel build, test coverage, and Python 3.10–3.12 CI. *(Added in `0.12.0a1`; `0.12.0a2` fixes the first mypy error; CI is pending.)*
5. **Release artifact validation** — install the built wheel and smoke-test the installed CLI in CI. *(Added in `0.13.0a1`; matrix result pending.)*
6. **Private local storage** — create bundle directories and files with owner-only POSIX permissions. *(Added in `0.14.0a1`.)*

## Current state

Phase 1 (capture foundation) is complete in `0.9.0a2`. Phase 2 (redaction and safety) is complete in `0.10.0a1`. Phase 3 (replay and CLI) is hardened in `0.11.0a3`. Phase 4 adds release checks and contributor/security docs in `0.12.0a2`. Version `0.13.0a1` adds a built-wheel installation smoke test to CI. Version `0.14.0a1` uses owner-only local bundle permissions on POSIX systems. These are pre-release source checkpoints, not published PyPI releases.

## Demo app

Install the demo extras with `pip install -e ".[demo]"` and run the example with `uvicorn examples.demo_app.main:app --reload`. A POST to `/orders` with an item missing `qty` triggers the intentional `KeyError` and should create a redacted JSON snapshot under `.reproguard/bundles/`.

For the current source checkout, install the CLI with `pip install -e ".[demo]"`. Run `reproguard list`, `reproguard show BUNDLE_ID`, `reproguard verify BUNDLE_ID`, or `reproguard replay BUNDLE_ID --app examples.demo_app.main:app`. `verify` scans a bundle for known secret keys and recognizable secret values; it cannot guarantee that every secret is found. Add `--override header.authorization="Bearer local-test-token"` to replace a redacted header. Add `--override body.items.0.qty=2` to set a JSON value by path. Add `--as-test tests/test_regression.py` to generate a pytest file. Use `0.14.0a1` for hands-on testing; it is a source checkpoint, not a published PyPI release.

Set middleware `max_bundles=500` to retain the newest 500 snapshots automatically. To manually keep only the newest 100 in the default bundle directory, run `reproguard prune --keep 100`.

Treat captured bundles as sensitive artifacts even when redaction is enabled. New bundle directories and files use owner-only permissions on POSIX systems; existing directories retain their permissions. Redaction is best-effort and the project does not capture environment variables.

## Benchmark

Run `python benchmarks/bench_overhead.py --requests 1000` to measure in-process baseline latency, middleware happy-path latency, and crash-path capture latency on your machine. The script prints p50 and p99; results depend on the local Python version, filesystem, and hardware. No benchmark result is claimed until measured.

## Current limitations

- Replays reproduce the HTTP request only. Database state, time, randomness, cache contents, and third-party responses are not recorded.
- Values replaced during redaction are replayed as `[REDACTED]`; use `--override` when a local test value is needed.
- Redaction is best-effort. Treat bundles as sensitive, restrict access, and apply a retention policy.
- Multipart uploads are omitted from body snapshots; streaming bodies, WebSockets, and non-ASGI frameworks are outside this initial version.
- `reproguard replay --as-test` generates an integration test that imports your app and replays the redacted request; review it before adding it to a suite.

See [CONTRIBUTING.md](CONTRIBUTING.md) for development checks, [SECURITY.md](SECURITY.md) for private vulnerability reporting, and [RELEASING.md](RELEASING.md) for the release checklist.
