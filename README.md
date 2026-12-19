# ReproGuard

ReproGuard is a Python ASGI middleware and CLI for capturing redacted crash snapshots and replaying them locally.

## Build phases

1. **Foundation and bundle format** — package layout, versioned bundle schema, safe local bundle I/O, and a demo crash app. *(Complete.)*
2. **Capture** — pure ASGI middleware, bounded request body capture, exception details, and crash bundle persistence. *(Available for early testing in `0.2.0a1`; basic redaction runs before persistence.)*
3. **Redaction and safety** — recursive key and value redaction, verification pass, fail-closed behavior, and user rules. *(Early redaction checkpoint: `0.3.0a1`; includes Unicode key normalization and selected encoded-secret detection.)*
4. **Replay and CLI** — app loading, ASGI replay, list/show/replay commands, and overrides. *(Available for early testing in `0.4.0a1`.)*
5. **Regression tests and hardening** — pytest generation, adversarial coverage, docs, CI, and measured performance. *(Test suite and CI matrix added in `0.6.0a1`; 16 tests and Ruff passed locally on Python 3.12 in `0.7.0a1`.)*
6. **Retention** — middleware bundle limits and manual pruning with `reproguard prune`. *(Available in `0.8.0a1`.)*
7. **Unsupported body safety** — multipart bodies are omitted; malformed JSON text gets key-value redaction. *(Available in `0.9.0a1`.)*

## Current state

Phase 1 provides the schema and local storage foundation. Version `0.2.0a1` added capture middleware. Version `0.3.0a1` hardened initial redaction. Version `0.4.0a1` added local replay, bundle inspection commands, and pytest generation. Version `0.5.0a1` added documentation and a benchmark. Version `0.6.0a1` added automated tests and CI; `0.6.0a2` passed locally on Python 3.12. Version `0.7.0a1` added bundle verification. Version `0.8.0a1` added retention. Version `0.9.0a1` improves safety for multipart and malformed JSON bodies. These are pre-release source checkpoints, not published PyPI releases.

## Demo app

Install the demo extras with `pip install -e ".[demo]"` and run the example with `uvicorn examples.demo_app.main:app --reload`. A POST to `/orders` with an item missing `qty` triggers the intentional `KeyError` and should create a redacted JSON snapshot under `.reproguard/bundles/`.

For the current source checkout, install the CLI with `pip install -e ".[demo]"`. Run `reproguard list`, `reproguard show BUNDLE_ID`, `reproguard verify BUNDLE_ID`, or `reproguard replay BUNDLE_ID --app examples.demo_app.main:app`. `verify` scans a bundle for known secret keys and recognizable secret values; it cannot guarantee that every secret is found. Add `--override header.authorization="Bearer local-test-token"` to replace a redacted header. Add `--override body.items.0.qty=2` to set a JSON value by path. Add `--as-test tests/test_regression.py` to generate a pytest file. Use `0.8.0a1` for hands-on testing; it is a source checkpoint, not a published PyPI release.

Set middleware `max_bundles=500` to retain the newest 500 snapshots automatically. To manually keep only the newest 100 in the default bundle directory, run `reproguard prune --keep 100`.

Treat captured bundles as sensitive artifacts even when redaction is enabled. Redaction is best-effort and the project does not capture environment variables.

## Benchmark

Run `python benchmarks/bench_overhead.py --requests 1000` to measure in-process baseline latency, middleware happy-path latency, and crash-path capture latency on your machine. The script prints p50 and p99; results depend on the local Python version, filesystem, and hardware. No benchmark result is claimed until measured.

## Current limitations

- Replays reproduce the HTTP request only. Database state, time, randomness, cache contents, and third-party responses are not recorded.
- Values replaced during redaction are replayed as `[REDACTED]`; use `--override` when a local test value is needed.
- Redaction is best-effort. Treat bundles as sensitive, restrict access, and apply a retention policy.
- Multipart uploads are omitted from body snapshots; streaming bodies, WebSockets, and non-ASGI frameworks are outside this initial version.
- `reproguard replay --as-test` currently generates a FastAPI `TestClient` test; use it as a starting point and review it before adding it to a suite.
