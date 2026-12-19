import pytest
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from reproguard.bundle import BundleError, new_bundle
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


@pytest.mark.asyncio
async def test_replay_recomputes_content_length_after_redaction():
    async def report_length(request: Request):
        body = await request.body()
        assert request.headers.get("content-length") == str(len(body))
        return JSONResponse({"content_length": request.headers.get("content-length")})

    application = Starlette(routes=[Route("/length", report_length, methods=["POST"])])
    bundle = crash_bundle()
    bundle["request"]["path"] = "/length"
    bundle["request"]["headers"]["content-length"] = "1"
    bundle["request"]["body"] = {
        "encoding": "text",
        "truncated": False,
        "content": "long body",
    }

    result = await replay_bundle(bundle, application)

    assert result.error is None
    assert result.status_code == 200


@pytest.mark.asyncio
async def test_replay_refuses_truncated_or_unsupported_body():
    application = Starlette(routes=[Route("/orders", buggy_order, methods=["POST"])])
    bundle = crash_bundle()
    bundle["request"]["body"]["truncated"] = True

    with pytest.raises(BundleError, match="truncated"):
        await replay_bundle(bundle, application)

    bundle["request"]["body"] = {
        "encoding": "unsupported",
        "truncated": False,
        "content": None,
    }
    with pytest.raises(BundleError, match="cannot be replayed"):
        await replay_bundle(bundle, application)
