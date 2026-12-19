from reproguard.bundle import new_bundle
from reproguard.testgen import generate_pytest


def test_generated_test_uses_redacted_values_and_app_import(tmp_path):
    bundle = new_bundle(
        request={
            "method": "POST",
            "path": "/orders",
            "query": {},
            "headers": {"authorization": "[REDACTED]", "content-type": "application/json"},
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
    assert "authorization" not in source
    assert "[REDACTED]" in source
    assert "assert response.status_code < 500" in source
