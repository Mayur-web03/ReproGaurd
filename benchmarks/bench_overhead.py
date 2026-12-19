"""Measure local ASGI happy-path overhead and crash capture cost."""

from __future__ import annotations

import argparse
import asyncio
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


async def measure_paired(
    baseline: httpx.AsyncClient, captured: httpx.AsyncClient, iterations: int
) -> tuple[list[float], list[float], list[float]]:
    baseline_samples = []
    captured_samples = []
    overhead_samples = []
    for index in range(iterations):
        clients = (baseline, captured) if index % 2 == 0 else (captured, baseline)
        elapsed = []
        for client in clients:
            started = time.perf_counter()
            await client.get("/")
            elapsed.append((time.perf_counter() - started) * 1000)
        baseline_elapsed, captured_elapsed = elapsed if index % 2 == 0 else elapsed[::-1]
        baseline_samples.append(baseline_elapsed)
        captured_samples.append(captured_elapsed)
        overhead_samples.append(captured_elapsed - baseline_elapsed)
    return baseline_samples, captured_samples, overhead_samples


async def run(iterations: int, crash_iterations: int) -> None:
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
            warmup = min(100, iterations)
            await measure(baseline, "/", warmup)
            await measure(captured, "/", warmup)
            baseline_samples, happy_samples, paired_overhead = await measure_paired(
                baseline, captured, iterations
            )
            crash_samples = await measure(captured, "/crash", crash_iterations)
        print(f"Warm-up requests per app: {warmup}")
        print(f"Paired happy-path requests per app: {iterations}")
        print(f"Crash capture requests: {crash_iterations}")
        _report("Baseline happy path", baseline_samples)
        _report("Middleware happy path", happy_samples)
        _report("Crash capture path", crash_samples)
        _report("Paired happy-path overhead", paired_overhead)


def _report(label: str, samples: list[float]) -> None:
    print(
        f"{label}: p50={percentile(samples, 0.50):.3f} ms  p99={percentile(samples, 0.99):.3f} ms"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--requests", type=int, default=1000, help="requests in each measurement case"
    )
    parser.add_argument("--crash-requests", type=int, default=100, help="crash captures to measure")
    args = parser.parse_args()
    if args.requests < 1:
        parser.error("--requests must be at least 1")
    if args.crash_requests < 1:
        parser.error("--crash-requests must be at least 1")
    asyncio.run(run(args.requests, args.crash_requests))


if __name__ == "__main__":
    main()
