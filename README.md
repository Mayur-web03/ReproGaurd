# ReproGuard

Capture a redacted snapshot when an ASGI request crashes, replay it against your local app, and turn it into a pytest regression test.

The published distribution is named **`reproguard-snapshot`**. The Python import and command stay **`reproguard`**.

## Install

ReproGuard supports Python 3.10 and newer.

```bash
python -m pip install reproguard-snapshot
```

To follow the FastAPI example below, install the optional demo dependencies too:

```bash
python -m pip install "reproguard-snapshot[demo]"
```

Check the installation:

```bash
reproguard version
reproguard --help
```

Expected version output:

```text
ReproGuard 0.15.0
```

If your Windows Git Bash session cannot launch the generated console command, use the Python module form instead. It accepts the same commands and options:

```bash
python -m reproguard.cli version
python -m reproguard.cli --help
```

## Add the middleware

Add ReproGuard to your ASGI app. This FastAPI example deliberately crashes when an order item has no `qty` field:

```python
# main.py
from fastapi import FastAPI
from reproguard import ReproGuardMiddleware

app = FastAPI()
app.add_middleware(
    ReproGuardMiddleware,
    output_dir=".reproguard/bundles",
    app_version="1.0.0",
    max_bundles=500,
)


@app.post("/orders")
async def create_order(order: dict):
    total = sum(item["price"] * item["qty"] for item in order["items"])
    return {"total": total}
```

Run the app from the directory containing `main.py`:

```bash
uvicorn main:app --reload
```

`max_bundles` is optional. Omit it to disable automatic pruning. The request body capture limit defaults to 64 KiB; you can change it with `max_body_bytes`.

## Capture a crash

In another terminal, send an order with an item missing `qty`:

```bash
curl -i -X POST http://127.0.0.1:8000/orders \
  -H "Authorization: Bearer local-demo-token" \
  -H "Content-Type: application/json" \
  -d '{"items":[{"price":3}]}'
```

The app returns an error, and ReproGuard writes a JSON bundle under `.reproguard/bundles/`. The authorization value is redacted before saving. If redaction or its verification fails, ReproGuard skips writing the bundle and preserves the app's original exception.

## Inspect and verify the bundle

List captured bundles and copy the six-character ID from the first column:

```bash
reproguard list
```

Inspect the selected bundle:

```bash
reproguard show BUNDLE_ID
```

Scan it for known sensitive keys and recognizable secret patterns:

```bash
reproguard verify BUNDLE_ID
```

`verify` is a safety check, not a guarantee that every secret has been found. Review bundles before sharing them.

## Replay locally

Run the saved request against your local ASGI app. `main:app` means the `app` object in `main.py`:

```bash
reproguard replay BUNDLE_ID --app main:app
```

For the example above, replay reports whether it reproduced the original `KeyError: 'qty'`. Fix the bug in your app, then replay again to confirm the request no longer raises an exception.

Redacted values are replayed as `[REDACTED]`. If a local reproduction needs a safe replacement value, use an override:

```bash
reproguard replay BUNDLE_ID --app main:app --override body.items.0.qty=2
```

Overrides support headers, query parameters, and dotted JSON body paths. Body values are parsed as JSON when possible. Example header override:

```bash
reproguard replay BUNDLE_ID --app main:app --override header.authorization="Bearer local-test-token"
```

## Generate a regression test

Generate a pytest file from the bundle:

```bash
reproguard replay BUNDLE_ID --app main:app --as-test tests/test_regression.py
```

Review the generated test, then run it:

```bash
pytest -q tests/test_regression.py
```

The generated test expects the app to handle the request without an exception or a 5xx response, so fix the underlying bug before expecting it to pass.

## Other CLI commands

| Command | Purpose |
|---|---|
| `reproguard version` | Print the installed version |
| `reproguard list` | List saved bundles |
| `reproguard show BUNDLE_ID` | Print one bundle as JSON |
| `reproguard verify BUNDLE_ID` | Scan for known unredacted sensitive data |
| `reproguard replay BUNDLE_ID --app module:app` | Replay a request against a local ASGI app |
| `reproguard prune --keep 100` | Keep only the newest 100 bundles |

Use `--bundles-dir PATH` with `list`, `show`, `verify`, `replay`, or `prune` to choose a non-default bundle directory.

## Security and limitations

- Treat bundles as sensitive files, even after redaction. Redaction is best-effort and can miss secrets.
- ReproGuard does not capture environment variables. New bundle directories and files use owner-only permissions on POSIX systems; Windows uses the directory's normal ACL behavior.
- Request bodies are bounded by `max_body_bytes`. Truncated and unsupported request bodies cannot be faithfully replayed. Multipart bodies are omitted; streaming request bodies and WebSockets are not supported.
- Replay sends the HTTP request only. It does not record database state, time, randomness, cache contents, or third-party responses.
- Replays run your app code locally. Review overrides and generated tests before running them.

## Benchmark

Run the in-process benchmark on your own machine:

```bash
python benchmarks/bench_overhead.py --requests 1000 --crash-requests 100
```

One local measurement (three runs) produced median run-level p50/p99 results:

| Case | p50 | p99 |
|---|---:|---:|
| Baseline happy path | 3.994 ms | 21.769 ms |
| Middleware happy path | 4.008 ms | 22.357 ms |
| Paired happy-path overhead | 0.016 ms | 13.023 ms |
| Crash capture path | 32.701 ms | 62.581 ms |

Measured on Windows 11, Python 3.12.10, httpx 0.29.0, and Starlette 1.11.1. The paired p50 overhead ranged from 0.003 to 0.050 ms and the p99 was noisy. This ASGITransport microbenchmark is from one machine; it is not a production-server or cross-platform performance guarantee.

## Development and releases

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, [SECURITY.md](SECURITY.md) for vulnerability reporting, and [RELEASING.md](RELEASING.md) for release procedures.
