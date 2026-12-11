# Contributing

1. Read [`AGENTS.md`](AGENTS.md).
2. Branch from `main` as `<type>/<topic>` (for example `feat/chapter-extract`); the pull request
   title is a Conventional Commit.
3. Set up and check with [uv](https://docs.astral.sh/uv/) (the environment is locked in `uv.lock`):

   ```bash
   uv sync --extra dev
   make check PYTHON=.venv/bin/python
   make full PYTHON=.venv/bin/python
   ```

   `make site` builds the documentation site into `_site/` after
   `uv pip install -r requirements-site.txt`.
4. Update `CHANGELOG.md` and the documentation that describes the change.

## Repository checks

Pull requests run `ci` (`make check` and `make full` in the locked environment), `pages` (the
documentation site builds) and the CoreForge SDLC baseline: `hygiene` (actionlint, zizmor,
gitleaks, typos, editorconfig, branch and title conventions) and `code` (Ruff with format, mypy,
dependency audit, licences), both pinned to a CoreForge release and blocking from the first pull
request (`CF-DEC-004`). CodeQL runs through GitHub's default setup.

## Releasing

`mediaforge release X.Y.Z` answers locally; the `release` workflow (manual, dry run by default)
runs the same check through CoreForge's `reusable-release.yml`, tags `vX.Y.Z` and publishes the
GitHub release. The Owner approves every release.
