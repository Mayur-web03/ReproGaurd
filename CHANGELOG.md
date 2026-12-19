# Changelog

## 0.15.0

- Prepared the first stable release as the `reproguard-snapshot` distribution while keeping the Python import package and CLI named `reproguard`.
- Added a tag-triggered public PyPI publishing workflow gated on the full test matrix and distribution checks.

## 0.15.0a1

- Warm up and pair baseline/middleware requests in the benchmark to reduce order bias.
- Documented local benchmark measurements and their environment and limitations.
- Added a manually triggered TestPyPI publishing rehearsal using Trusted Publishing.

## 0.14.0a1

- Create new bundle directories with owner-only permissions and write bundle files as owner-only on POSIX systems.

## 0.13.0a1

- Added a CI smoke test that installs the built wheel and runs the installed CLI.
- Added a release checklist for a future TestPyPI/PyPI release.

## 0.12.0a2

- Added the missing type annotation for the queued ASGI request messages.

## 0.12.0a1

- Added contributor and security reporting guidance.
- Added mypy and wheel build checks to the Python CI matrix.

## 0.11.0a3

- Made the CLI replay integration test independent of source checkout import paths.

## 0.11.0a2

- Made the demo app and examples explicit Python packages to avoid namespace collisions in CI.

## 0.11.0a1

- Refuse to replay truncated or unsupported request bodies.
- Recalculate request content length after redaction or overrides.
- Generate regression tests through the replay helper, avoiding a second crash bundle.
- Compare replayed exception type and message when reporting a match.

## 0.10.0a1

- Completed Phase 2 redaction with high-entropy and URL-safe Base64 detection, duplicate form preservation, string-based custom patterns, and an independent middleware verification pass.
- Added a 90% `redact.py` coverage threshold to CI.

## 0.9.0a2

- Completed Phase 1 capture with a bounded pre-read and unchanged ASGI body pass-through.
- Added tests for early handler crashes and full oversized request delivery.

## 0.9.0a1

- Omit multipart request bodies from crash bundles.
- Redact recognizable secret key-value pairs in malformed JSON text.

## 0.8.0a1

- Added automatic retention with the optional middleware `max_bundles` setting.
- Added `reproguard prune --keep N` for manual cleanup.

## 0.7.0a1

- Added `reproguard verify` to scan bundles for known unredacted secret keys and recognizable secret values.

## 0.6.0a2

- Verified the suite on Python 3.12: 13 tests pass and Ruff reports no issues.
- Made nested body overrides non-mutating and added list-index override support.
- Added standard ignores for virtual environments and generated files.

## 0.6.0a1

- Added bundle, redaction, middleware, replay, and test-generation coverage.
- Added GitHub Actions CI across Python 3.10, 3.11, and 3.12.

## 0.5.0a1

- Added documentation for the current CLI and known limitations.
- Added an in-process benchmark for happy-path overhead and crash capture cost.

## 0.4.0a1

- Added local ASGI replay, bundle `list` and `show` commands, overrides, and pytest generation.

## 0.3.0a1

- Hardened key redaction with Unicode normalization and selected encoded-secret detection.

## 0.2.0a1

- Added bounded ASGI request capture and initial redaction before bundle persistence.

## 0.1.0

- Added the versioned bundle schema, atomic local storage, and demo application.
