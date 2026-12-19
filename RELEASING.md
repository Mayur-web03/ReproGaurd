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

Do not publish a pre-release checkpoint as a stable release. Use the manually triggered `TestPyPI rehearsal` workflow to rehearse the upload and install flow before the first public PyPI release.

## TestPyPI rehearsal setup

The workflow builds and checks the distributions, then publishes them only to TestPyPI. It never uploads to public PyPI. Before the first run:

1. Create a TestPyPI account and configure a Trusted Publisher for project `reproguard`, repository `Mayur-web03/ReproGaurd`, workflow `testpypi.yml`, and GitHub environment `testpypi`.
2. In GitHub repository settings, create the `testpypi` environment. No API token is needed; the workflow uses GitHub OIDC Trusted Publishing.
3. Merge the release preparation branch, confirm CI is green, then run **Actions → TestPyPI rehearsal → Run workflow** on the intended release commit.
4. Install the uploaded version into a clean virtual environment and check `reproguard version` and the CLI help before preparing a stable release.

TestPyPI and PyPI are separate package indexes. A successful TestPyPI upload does not publish anything to public PyPI.
