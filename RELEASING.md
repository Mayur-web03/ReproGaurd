# Release checklist

Before publishing a ReproGuard release:

1. Merge the reviewed phase branches into the default branch.
2. Confirm the Python 3.10, 3.11, and 3.12 CI matrix passes.
3. Keep the version in `pyproject.toml` and `src/reproguard/__init__.py` synchronized; update `CHANGELOG.md` and the README checkpoint.
4. Build and validate distributions:

   ```bash
   python -m build
   python -m twine check dist/*
   ```

5. Test the wheel in a clean environment and verify the installed `reproguard` command.
6. For a stable release, confirm the README limitations and best-effort redaction statements still match the implementation.

Do not publish a pre-release checkpoint as a stable release. Use TestPyPI to rehearse the upload and install flow before the first public PyPI release.
