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

The public PyPI name `reproguard` belongs to another project. The first stable ReproGuard release is prepared under the distribution name `reproguard-snapshot`; the import package and CLI remain `reproguard`. Search did not find a listing for `reproguard-snapshot`, but the name is confirmed only when the index accepts registration/upload.

Do not publish a pre-release checkpoint as a stable release. Use the manually triggered `TestPyPI rehearsal` workflow to rehearse the upload and install flow before public release. A separate tag-triggered workflow publishes only `v0.15.0` to public PyPI.

## TestPyPI rehearsal setup

The workflow builds and checks the distributions, then publishes them only to TestPyPI. It never uploads to public PyPI. Before the first run:

1. Create a TestPyPI account and configure a Trusted Publisher for project `reproguard-snapshot`, repository `Mayur-web03/ReproGaurd`, workflow `testpypi.yml`, and GitHub environment `testpypi`.
2. In GitHub repository settings, create the `testpypi` environment. No API token is needed; the workflow uses GitHub OIDC Trusted Publishing.
3. Merge the release preparation branch, confirm CI is green, then run **Actions → TestPyPI rehearsal → Run workflow** on the intended release commit.
4. Install the uploaded version into a clean virtual environment with `python -m pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ reproguard-snapshot==0.15.0`, then check `python -m reproguard.cli version` and `python -m reproguard.cli --help`.

TestPyPI and PyPI are separate package indexes. A successful TestPyPI upload does not publish anything to public PyPI.

## Public PyPI setup and release

1. After the TestPyPI rehearsal passes, register a PyPI Trusted Publisher for project `reproguard-snapshot`, repository `Mayur-web03/ReproGaurd`, workflow `publish-pypi.yml`, and GitHub environment `pypi`.
2. Create the GitHub `pypi` environment and require reviewer approval before its publishing job can run.
3. Merge the release branch and confirm the Python 3.10–3.12 CI matrix is green on the release commit.
4. Confirm `pyproject.toml` and `src/reproguard/__init__.py` both say `0.15.0`, then push the tag `v0.15.0`. The workflow validates the tag/version match, runs lint, type checking and tests, builds and checks the distributions, then publishes to PyPI with Trusted Publishing.
