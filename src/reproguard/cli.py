"""Command line interface for local ReproGuard bundles."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import typer

from reproguard import __version__
from reproguard.bundle import BundleError, find_bundle, load_bundle, prune_bundles
from reproguard.redact import contains_unredacted_sensitive_data
from reproguard.replay import load_app, replay_bundle
from reproguard.testgen import generate_pytest

app = typer.Typer(help="Inspect and replay ReproGuard crash bundles.", no_args_is_help=True)


@app.command("version")
def version() -> None:
    typer.echo(f"ReproGuard {__version__}")


@app.command("list")
def list_bundles(
    bundles_dir: Path = typer.Option(Path(".reproguard/bundles"), "--bundles-dir"),
) -> None:
    rows = []
    for path in sorted(bundles_dir.glob("*.json"), reverse=True):
        try:
            bundle = load_bundle(path)
        except BundleError as exc:
            typer.echo(f"Skipping {path.name}: {exc}", err=True)
            continue
        request, error = bundle["request"], bundle["error"]
        rows.append(
            (
                bundle["bundle_id"],
                bundle["captured_at"],
                error.get("type", "Error"),
                f"{request.get('method', '?')} {request.get('path', '?')}",
            )
        )
    if not rows:
        typer.echo("No bundles found.")
        return
    typer.echo(f"{'ID':8} {'CAPTURED (UTC)':26} {'ERROR':20} ENDPOINT")
    for bundle_id, captured, error_type, endpoint in rows:
        typer.echo(f"{bundle_id:8} {captured:26} {error_type[:20]:20} {endpoint}")


@app.command("show")
def show_bundle(
    bundle_id: str,
    bundles_dir: Path = typer.Option(Path(".reproguard/bundles"), "--bundles-dir"),
) -> None:
    try:
        bundle = load_bundle(find_bundle(bundle_id, bundles_dir))
    except BundleError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2) from exc
    typer.echo(json.dumps(bundle, ensure_ascii=False, indent=2))


@app.command("verify")
def verify_bundle(
    bundle_id: str,
    bundles_dir: Path = typer.Option(Path(".reproguard/bundles"), "--bundles-dir"),
) -> None:
    """Scan a bundle for known secret keys and recognizable secret values."""
    try:
        bundle = load_bundle(find_bundle(bundle_id, bundles_dir))
    except BundleError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2) from exc
    if contains_unredacted_sensitive_data(bundle):
        typer.echo(
            f"Bundle {bundle_id}: known sensitive data found; treat this file as sensitive.",
            err=True,
        )
        raise typer.Exit(1)
    typer.echo(f"Bundle {bundle_id}: no known sensitive data found.")


@app.command("prune")
def prune_command(
    keep: int = typer.Option(100, "--keep", min=1, help="Number of newest bundles to retain"),
    bundles_dir: Path = typer.Option(Path(".reproguard/bundles"), "--bundles-dir"),
) -> None:
    """Delete older bundle files and retain only the newest ``--keep`` files."""
    try:
        removed = prune_bundles(bundles_dir, keep=keep)
    except (OSError, ValueError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2) from exc
    typer.echo(f"Removed {len(removed)} bundle(s); retained up to {keep}.")


@app.command("replay")
def replay_command(
    bundle_id: str,
    app_path: str = typer.Option(..., "--app", help="ASGI app in module:attribute format"),
    as_test: Path | None = typer.Option(None, "--as-test", help="Write a pytest regression test"),
    override: list[str] = typer.Option(
        [], "--override", help="Override header.name, query.name, or body.path=value"
    ),
    bundles_dir: Path = typer.Option(Path(".reproguard/bundles"), "--bundles-dir"),
) -> None:
    try:
        bundle = load_bundle(find_bundle(bundle_id, bundles_dir))
        if as_test is not None:
            generated = generate_pytest(bundle, as_test, app_path)
            typer.echo(f"Generated {generated}")
            return
        loaded_app = load_app(app_path)
        result = asyncio.run(
            replay_bundle(bundle, loaded_app, overrides=_parse_overrides(override))
        )
    except (BundleError, ImportError, AttributeError, ValueError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2) from exc

    request, original = bundle["request"], bundle["error"]
    typer.echo(f"Replaying {request.get('method')} {request.get('path')} (bundle {bundle_id}) ...")
    original_label = f"{original.get('type')}: {original.get('message')}"
    if result.error is not None:
        replay_label = f"{type(result.error).__name__}: {result.error}"
        match = type(result.error).__name__ == original.get("type") and str(
            result.error
        ) == original.get("message")
        typer.echo("\nCRASH REPRODUCED" if match else "\nCRASHED WITH DIFFERENT ERROR")
        typer.echo(f"Original error : {original_label}")
        typer.echo(f"Replayed error : {replay_label}")
        typer.echo(f"Match          : {'YES' if match else 'NO'}")
    else:
        typer.echo(f"\nNO EXCEPTION   status={result.status_code}")
        typer.echo(f"Original error : {original_label}")
        if result.status_code is not None and result.status_code >= 500:
            typer.echo("Replayed       : server error response (HTTP error handling did not raise)")
        else:
            typer.echo("Replayed       : no exception (fixed)")


def _parse_overrides(items: list[str]) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {"headers": {}, "query": {}, "body": {}}
    for item in items:
        if "=" not in item:
            raise ValueError(f"invalid override {item!r}; expected category.name=value")
        key, value = item.split("=", 1)
        category, separator, name = key.partition(".")
        if not separator or category not in {"header", "headers", "query", "body"} or not name:
            raise ValueError(
                f"invalid override {item!r}; use header.name, query.name, or body.path"
            )
        parsed_value = value
        if category == "body":
            try:
                parsed_value = json.loads(value)
            except json.JSONDecodeError:
                pass
        result["headers" if category in {"header", "headers"} else category][name] = parsed_value
    return result


if __name__ == "__main__":
    app()
