import pytest
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from reproguard.bundle import new_bundle
from reproguard.middleware import ReproGuardMiddleware
from reproguard.replay import replay_bundle


async def buggy_order(request: Request):
    data = await request.json()
    return JSONResponse({"total": sum(item["price"] * item["qty"] for item in data["items"])})


def crash_bundle():
    return new_bundle(
        request={
            "method": "POST",
            "path": "/orders",
            "query": {},
            "headers": {"content-type": "application/json"},
            "body": {"encoding": "json", "truncated": False, "content": {"items": [{"price": 5}]}},
        },
        error={"type": "KeyError", "message": "'qty'", "traceback": []},
    )


@pytest.mark.asyncio
async def test_replay_reproduces_error_without_creating_another_bundle(tmp_path):
    application = Starlette(
        routes=[Route("/orders", buggy_order, methods=["POST"])],
        middleware=[Middleware(ReproGuardMiddleware, output_dir=tmp_path)],
    )

    result = await replay_bundle(crash_bundle(), application)

    assert isinstance(result.error, KeyError)
    assert result.status_code is None
    assert list(tmp_path.glob("*.json")) == []


@pytest.mark.asyncio
async def test_replay_with_body_override_avoids_the_crash():
    application = Starlette(routes=[Route("/orders", buggy_order, methods=["POST"])])

    result = await replay_bundle(
        crash_bundle(), application, overrides={"body": {"items.0.qty": 2}}
    )

    assert result.error is None
    assert result.status_code == 200
