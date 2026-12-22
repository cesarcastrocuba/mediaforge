# Onboarding

This page gets a new contributor, human or agent, from a fresh clone to a first pull request.

## 1. Read the rules

[`AGENTS.md`](https://github.com/cesarcastrocuba/mediaforge/blob/main/AGENTS.md) gives the roles
(Owner, Implementer, Reviewer) and the rules: no Phase 1 choice is implemented before the Owner
approves its decision, callers pin MediaForge by a released commit, and voice recordings and voice
models are never committed. [Status](project/status.qmd) and [Decisions](project/decisions.qmd) say
where things stand.

## 2. Set up

```bash
git clone https://github.com/cesarcastrocuba/mediaforge
cd mediaforge
uv sync --extra dev
make check PYTHON=".venv/bin/python"
```

The unit tests need none of the media tools. To make a video, follow
[Install](get-started/install.qmd) and [Quickstart](get-started/quickstart.qmd).

## 3. Find your way

- [The pipeline](get-started/the-pipeline.md): the steps from script to release.
- [Architecture](architecture.md): the modules and their boundaries.
- [Codebase guide](codebase-guide.md): where each file lives and which test covers it.

## 4. Make a change

Branch from `main` as `<type>/<topic>`, keep the change to one subject, run `make check` (and
`make full` before handing off), update `CHANGELOG.md` and the pages that describe the change, and
open a pull request whose title is a Conventional Commit ([Contributing](../CONTRIBUTING.md)). A
different person or agent reviews it; the Owner merges.
