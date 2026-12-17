# Status

**This file is the single source of current status for MediaForge.** Decisions and their
rationale live only in [`docs/decisions.md`](docs/decisions.md).

**Updated:** 2026-12-16

| Item | State |
| --- | --- |
| Repository | Public, created by the Owner (`MF-DEC-001`) |
| Phase | 2, pilot: one overview video per handbook, English first; hardening before `v0.1.0` |
| SDLC baseline | `hygiene`, `code` and `release` pinned to CoreForge `v0.20.0`, blocking (`CF-DEC-004`); CI also runs the unit tests on Windows and macOS and a render smoke test on Linux |
| CLI | `init`, `config`, `doctor`, `narrate`, `podcast`, `render`, `build`, `validate`, `publish`, `compose`, `status`, `release`; settings from `mediaforge.toml`, `MEDIAFORGE_*` and the user's `config.toml` (`MF-DEC-013`) |
| Documentation site | `pages` workflow: `coreforge-docsite` with the DesignForge `0.9.3` site theme, deployed from `main` to <https://cesarcastrocuba.github.io/mediaforge/> |
| Architecture | Phase 1 decided by the Owner on 2026-12-11 (`MF-DEC-002` to `MF-DEC-009`); Chatterbox Multilingual (`MF-DEC-010`); podcast, media index and configuration (`MF-DEC-011` to `MF-DEC-013`) |
| Voice | English reference recordings in the private recordings repository; the Owner's voice profile lives in his user configuration, never in a repository |
| Chapter videos | `figure` scenes reveal the book's Graphviz figures with DiagramForge (MF-DEC-014, proposed); pilot script for Solutions Architecture chapter 1 in review in the book |
| Videos | The three overviews (Solutions, Software and Enterprise Architecture) built with `mediaforge build` and passed by `validate` on the Owner's PC; none published yet. Scripts in each book at `video/overview/script.md` |

## Next actions

1. The Owner tags `v0.1.0` (`mediaforge release 0.1.0`). The end-to-end run on his PC on
   2026-12-16 built and validated the three overviews; `voice.model_revision` is pinned to the
   weights it used.
3. With the Owner's go-ahead, `mediaforge publish --yes` for the three overviews (release assets,
   `media.lock.json`, podcast feed), and the YouTube upload by hand (`MF-DEC-008`).
4. HandbookForge decides how a book reads `media.lock.json` and serves the feed (Phase 3).
