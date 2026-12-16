# Agent and contributor instructions

These rules apply to every contributor, human or AI, whatever tool or model is used. They describe
**roles, not products**. Status lives only in [`STATUS.md`](STATUS.md); decisions live only in
[`docs/decisions.md`](docs/decisions.md).

## Mission

Maintain MediaForge, the video product of the forges: one video per chapter of the handbooks (and
an overview of each book), narrated, subtitled and reproducible from the book repositories. MediaForge builds on
CoreForge (SDLC baseline, forge contract, site generator), DesignForge (look) and DiagramForge
(diagrams), each pinned by a released commit and never copied. Book content stays in the books;
anything generic goes to CoreForge, DesignForge or DiagramForge.

## Roles

| Role | Responsibility |
| --- | --- |
| **Owner** | Approves decisions marked *Owner* (each architecture decision of Phase 1), voice and asset licences and releases. Merges to `main`. |
| **Implementer** | Makes one scoped change in an exclusive write set, runs the checks and records evidence. |
| **Reviewer** | A *different* person or agent. Reviews the exact pull-request HEAD and posts classified findings. |

An implementer must never review or merge their own work.

## Workflow

1. Read `STATUS.md`, `docs/decisions.md` and the pull request or issue that scopes the change.
2. Create a short-lived branch from `main` named `<type>/<topic>`; the pull request title is a
   Conventional Commit.
3. Run `make check` (and `make full` before handoff) and record the commands and results in the
   pull request.
4. The Owner merges (squash only) and approves releases.

## Rules

- No Phase 1 choice (video engine, voices, hardware, recordings, scripts, format and subtitles,
  hosting, avatar) is implemented before the Owner approves its decision record.
- Callers pin MediaForge by a released commit; MediaForge pins CoreForge, DesignForge and
  DiagramForge the same way. Released tags are never moved or deleted.
- Never invent build results or validation claims. Report the commands actually run.
- No secrets, personal data or unlicensed third-party assets. Voice recordings and voice models
  are never committed to this public repository.
- Repository documentation is written in English.
