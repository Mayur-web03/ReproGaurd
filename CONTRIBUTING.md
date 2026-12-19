# Contributing

## Development setup

Use Python 3.10 or newer. From a checkout, install the project and development tools:

```bash
python -m pip install -e ".[demo,dev]"
```

## Checks

Before opening a pull request, run:

```bash
ruff check src tests benchmarks
ruff format --check src tests benchmarks
mypy src/reproguard
pytest -q --cov=reproguard.redact --cov-report=term-missing --cov-fail-under=90
python -m build
```

Keep changes focused, add regression coverage for behavior changes, and avoid including real request data or credentials in fixtures.

## Pull requests

Use a phase-specific branch and describe the user-visible behavior, safety considerations, and checks run. Wait for the Python 3.10–3.12 CI matrix to pass before merging.
