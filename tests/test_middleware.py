import json

import httpx
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.routing import Route

from reproguard.middleware import ReproGuardMiddleware


async def crash(request: Request):
    await request.body()
    raise KeyError("qty")


async def test_middleware_writes_only_redacted_bundle(tmp_path):
    application = Starlette(
        routes=[Route("/orders", crash, methods=["POST"])],
        middleware=[Middleware(ReproGuardMiddleware, output_dir=tmp_path, app_version="test")],
    )
    transport = httpx.ASGITransport(app=application, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/orders?token=query-secret",
            headers={"Authorization": "Bearer header-secret", "Content-Type": "application/json"},
            json={"password": "body-secret", "items": [{"price": 5}]},
        )

    assert response.status_code == 500
    files = list(tmp_path.glob("*.json"))
    assert len(files) == 1
    serialized = files[0].read_text(encoding="utf-8")
    bundle = json.loads(serialized)
    assert bundle["request"]["headers"]["authorization"] == "[REDACTED]"
    assert bundle["request"]["query"]["token"] == "[REDACTED]"
    assert bundle["request"]["body"]["content"]["password"] == "[REDACTED]"
    assert "header-secret" not in serialized
    assert "query-secret" not in serialized
    assert "body-secret" not in serialized


async def test_capture_failure_does_not_replace_original_http_behavior(tmp_path, monkeypatch):
    import reproguard.middleware as middleware_module

    original_redact = middleware_module.redact

    def fail_redaction(*args, **kwargs):
        raise RuntimeError("redactor unavailable")

    monkeypatch.setattr(middleware_module, "redact", fail_redaction)
    application = Starlette(
        routes=[Route("/orders", crash, methods=["POST"])],
        middleware=[Middleware(ReproGuardMiddleware, output_dir=tmp_path)],
    )
    transport = httpx.ASGITransport(app=application, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/orders", json={"items": []})

    monkeypatch.setattr(middleware_module, "redact", original_redact)
    assert response.status_code == 500
    assert list(tmp_path.glob("*.json")) == []


async def test_large_body_is_capped_and_flagged(tmp_path):
    async def crash_after_read(request: Request):
        await request.body()
        raise RuntimeError("large body")

    application = Starlette(
        routes=[Route("/crash", crash_after_read, methods=["POST"])],
        middleware=[Middleware(ReproGuardMiddleware, output_dir=tmp_path, max_body_bytes=8)],
    )
    transport = httpx.ASGITransport(app=application, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/crash", content=b"0123456789abcdef", headers={"content-type": "text/plain"}
        )

    assert response.status_code == 500
    bundle = json.loads(next(tmp_path.glob("*.json")).read_text(encoding="utf-8"))
    assert bundle["request"]["body"]["content"] == "01234567"
    assert bundle["request"]["body"]["truncated"] is True


async def test_middleware_auto_prunes_to_configured_limit(tmp_path):
    application = Starlette(
        routes=[Route("/orders", crash, methods=["POST"])],
        middleware=[Middleware(ReproGuardMiddleware, output_dir=tmp_path, max_bundles=1)],
    )
    transport = httpx.ASGITransport(app=application, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        await client.post("/orders", json={"password": "first"})
        await client.post("/orders", json={"password": "second"})

    assert len(list(tmp_path.glob("*.json"))) == 1


async def test_multipart_body_is_omitted_from_bundle(tmp_path):
    application = Starlette(
        routes=[Route("/orders", crash, methods=["POST"])],
        middleware=[Middleware(ReproGuardMiddleware, output_dir=tmp_path)],
    )
    transport = httpx.ASGITransport(app=application, raise_app_exceptions=False)
    multipart_body = (
        b'--boundary\r\nContent-Disposition: form-data; name="password"\r\n\r\n'
        b"multipart-secret\r\n--boundary--\r\n"
    )
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/orders",
            content=multipart_body,
            headers={"content-type": "multipart/form-data; boundary=boundary"},
        )

    assert response.status_code == 500
    serialized = next(tmp_path.glob("*.json")).read_text(encoding="utf-8")
    bundle = json.loads(serialized)
    assert bundle["request"]["body"]["encoding"] == "unsupported"
    assert bundle["request"]["body"]["content"] is None
    assert "multipart-secret" not in serialized
