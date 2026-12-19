from typer.testing import CliRunner

from reproguard.bundle import new_bundle, save_bundle
from reproguard.cli import app

runner = CliRunner()


def test_list_and_show_commands_read_saved_bundle(tmp_path):
    bundle = new_bundle(
        request={
            "method": "GET",
            "path": "/reports",
            "query": {},
            "headers": {},
            "body": {"encoding": "text", "truncated": False, "content": ""},
        },
        error={"type": "ValueError", "message": "bad report", "traceback": []},
    )
    save_bundle(bundle, tmp_path)

    listed = runner.invoke(app, ["list", "--bundles-dir", str(tmp_path)])
    shown = runner.invoke(app, ["show", bundle["bundle_id"], "--bundles-dir", str(tmp_path)])

    assert listed.exit_code == 0
    assert bundle["bundle_id"] in listed.stdout
    assert "GET /reports" in listed.stdout
    assert shown.exit_code == 0
    assert '"bad report"' in shown.stdout


def test_replay_cli_matches_demo_crash_and_suppresses_capture(tmp_path):
    bundle = new_bundle(
        request={
            "method": "POST",
            "path": "/orders",
            "query": {},
            "headers": {"content-type": "application/json"},
            "body": {
                "encoding": "json",
                "truncated": False,
                "content": {"items": [{"price": 3}]},
            },
        },
        error={"type": "KeyError", "message": "'qty'", "traceback": []},
    )
    save_bundle(bundle, tmp_path)

    result = runner.invoke(
        app,
        [
            "replay",
            bundle["bundle_id"],
            "--app",
            "examples.demo_app.main:app",
            "--bundles-dir",
            str(tmp_path),
        ],
    )

    assert result.exit_code == 0, f"{result.output}\n{result.exception!r}"
    assert "CRASH REPRODUCED" in result.stdout
    assert "Match          : YES" in result.stdout
