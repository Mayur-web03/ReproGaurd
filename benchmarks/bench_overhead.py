"""Measure local ASGI happy-path overhead and crash capture cost."""

from __future__ import annotations

import argparse
import asyncio
import statistics
import tempfile
import time
from pathlib import Path

import httpx
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from reproguard import ReproGuardMiddleware


async def endpoint(request: Request) -> Response:
    if request.url.path == "/crash":
        raise RuntimeError("benchmark deliberate crash")
    return Response("ok")


def percentile(samples: list[float], quantile: float) -> float:
    ordered = sorted(samples)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * quantile)))
    return ordered[index]


async def measure(client: httpx.AsyncClient, path: str, iterations: int) -> list[float]:
    samples = []
    for _ in range(iterations):
        started = time.perf_counter()
        await client.get(path)
        samples.append((time.perf_counter() - started) * 1000)
    return samples


async def run(iterations: int) -> None:
    with tempfile.TemporaryDirectory(prefix="reproguard-bench-") as directory:
        routes = [Route("/", endpoint), Route("/crash", endpoint)]
        baseline_app = Starlette(routes=routes)
        capture_app = Starlette(
            routes=routes,
            middleware=[
                Middleware(
                    ReproGuardMiddleware, output_dir=Path(directory), app_version="benchmark"
                )
            ],
        )
        baseline_transport = httpx.ASGITransport(app=baseline_app, raise_app_exceptions=False)
        capture_transport = httpx.ASGITransport(app=capture_app, raise_app_exceptions=False)
        async with (
            httpx.AsyncClient(
                transport=baseline_transport, base_url="http://bench.local"
            ) as baseline,
            httpx.AsyncClient(
                transport=capture_transport, base_url="http://bench.local"
            ) as captured,
        ):
            baseline_samples = await measure(baseline, "/", iterations)
            happy_samples = await measure(captured, "/", iterations)
            crash_samples = await measure(captured, "/crash", iterations)
        print(f"Requests per case: {iterations}")
        _report("Baseline happy path", baseline_samples)
        _report("Middleware happy path", happy_samples)
        _report("Crash capture path", crash_samples)
        overhead = statistics.median(happy_samples) - statistics.median(baseline_samples)
        print(f"Median happy-path overhead: {overhead:.3f} ms")


def _report(label: str, samples: list[float]) -> None:
    print(
        f"{label}: p50={percentile(samples, 0.50):.3f} ms  p99={percentile(samples, 0.99):.3f} ms"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--requests", type=int, default=1000, help="requests in each measurement case"
    )
    args = parser.parse_args()
    if args.requests < 1:
        parser.error("--requests must be at least 1")
    asyncio.run(run(args.requests))


if __name__ == "__main__":
    main()
