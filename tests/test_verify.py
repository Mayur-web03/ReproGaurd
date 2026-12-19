import json

from typer.testing import CliRunner

from reproguard.bundle import new_bundle, save_bundle
from reproguard.cli import app
from reproguard.redact import contains_unredacted_sensitive_data

runner = CliRunner()


def test_verify_detects_raw_sensitive_key_and_secret_value():
    assert contains_unredacted_sensitive_data(
        {"request": {"headers": {"authorization": "Bearer top-secret"}}}
    )


def test_verify_accepts_a_redacted_bundle(tmp_path):
    bundle = new_bundle(
        request={
            "method": "GET",
            "path": "/",
            "query": {"token": "[REDACTED]"},
            "headers": {"authorization": "[REDACTED]"},
            "body": {"encoding": "text", "truncated": False, "content": ""},
        },
        error={"type": "RuntimeError", "message": "failed", "traceback": []},
    )
    save_bundle(bundle, tmp_path)

    result = runner.invoke(app, ["verify", bundle["bundle_id"], "--bundles-dir", str(tmp_path)])

    assert result.exit_code == 0
    assert "no known sensitive data found" in result.stdout


def test_verify_reports_sensitive_value_in_bundle(tmp_path):
    bundle = new_bundle(
        request={
            "method": "GET",
            "path": "/",
            "query": {},
            "headers": {"x-note": "Bearer raw-token-value"},
            "body": {"encoding": "text", "truncated": False, "content": ""},
        },
        error={"type": "RuntimeError", "message": "failed", "traceback": []},
    )
    path = save_bundle(bundle, tmp_path)
    raw_bundle = json.loads(path.read_text(encoding="utf-8"))
    raw_bundle["request"]["headers"]["x-note"] = "Bearer raw-token-value"
    path.write_text(json.dumps(raw_bundle), encoding="utf-8")

    result = runner.invoke(app, ["verify", bundle["bundle_id"], "--bundles-dir", str(tmp_path)])

    assert result.exit_code == 1
    assert "known sensitive data found" in result.stderr
