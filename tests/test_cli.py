import sys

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


def test_replay_cli_matches_error_from_imported_app(tmp_path):
    app_module = tmp_path / "sample_app.py"
    app_module.write_text(
        "from starlette.applications import Starlette\n"
        "from starlette.requests import Request\n"
        "from starlette.routing import Route\n"
        "async def handle(request: Request):\n"
        "    data = await request.json()\n"
        "    return data['items'][0]['qty']\n"
        "app = Starlette(routes=[Route('/orders', handle, methods=['POST'])])\n",
        encoding="utf-8",
    )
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
    sys.path.insert(0, str(tmp_path))
    try:
        result = runner.invoke(
            app,
            [
                "replay",
                bundle["bundle_id"],
                "--app",
                "sample_app:app",
                "--bundles-dir",
                str(tmp_path),
            ],
        )
    finally:
        sys.path.remove(str(tmp_path))

    assert result.exit_code == 0, f"{result.output}\n{result.exception!r}"
    assert "CRASH REPRODUCED" in result.stdout
    assert "Match          : YES" in result.stdout
