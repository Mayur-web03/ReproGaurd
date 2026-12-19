import runpy
import sys

import pytest

from reproguard.bundle import BundleError, new_bundle
from reproguard.testgen import generate_pytest


def test_generated_test_uses_redacted_values_and_app_import(tmp_path):
    bundle = new_bundle(
        request={
            "method": "POST",
            "path": "/orders",
            "query": {},
            "headers": {
                "authorization": "[REDACTED]",
                "content-type": "application/json",
                "content-length": "123",
            },
            "body": {
                "encoding": "json",
                "truncated": False,
                "content": {"password": "[REDACTED]", "items": [{"price": 5}]},
            },
        },
        error={"type": "KeyError", "message": "'qty'", "traceback": []},
    )

    output = generate_pytest(bundle, tmp_path / "test_regression.py", "examples.demo_app.main:app")
    source = output.read_text(encoding="utf-8")

    assert "importlib.import_module" in source
    assert "reproguard.replay import replay_bundle" in source
    assert "authorization" not in source
    assert "content-length" not in source
    assert "[REDACTED]" in source
    assert "assert result.error is None" in source


def test_generated_pytest_executes_against_the_target_app(tmp_path):
    app_module = tmp_path / "fixed_app.py"
    app_module.write_text(
        "from starlette.applications import Starlette\n"
        "from starlette.responses import Response\n"
        "from starlette.routing import Route\n"
        "async def handle(request):\n"
        "    await request.body()\n"
        "    return Response(status_code=422)\n"
        "app = Starlette(routes=[Route('/orders', handle, methods=['POST'])])\n",
        encoding="utf-8",
    )
    bundle = new_bundle(
        request={
            "method": "POST",
            "path": "/orders",
            "query": {},
            "headers": {"content-type": "application/json"},
            "body": {"encoding": "json", "truncated": False, "content": {"items": []}},
        },
        error={"type": "KeyError", "message": "'qty'", "traceback": []},
    )
    output = generate_pytest(bundle, tmp_path / "generated_test.py", "fixed_app:app")
    sys.path.insert(0, str(tmp_path))
    try:
        namespace = runpy.run_path(str(output))
        namespace[f"test_regression_{bundle['bundle_id']}"]()
    finally:
        sys.path.remove(str(tmp_path))


def test_testgen_rejects_incomplete_snapshot(tmp_path):
    bundle = new_bundle(
        request={
            "method": "POST",
            "path": "/upload",
            "query": {},
            "headers": {},
            "body": {"encoding": "unsupported", "truncated": False, "content": None},
        },
        error={"type": "RuntimeError", "message": "upload", "traceback": []},
    )

    with pytest.raises(BundleError, match="cannot be replayed"):
        generate_pytest(bundle, tmp_path / "test_bad.py", "main:app")
