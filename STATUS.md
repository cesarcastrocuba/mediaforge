# Status

**This file is the single source of current status for MediaForge.** Decisions and their
rationale live only in [`docs/decisions.md`](docs/decisions.md).

**Updated:** 2026-12-17

| Item | State |
| --- | --- |
| Repository | Public, created by the Owner (`MF-DEC-001`) |
| Release | `v0.2.0` (2026-12-17), the first tagged release |
| Phase | 2 done: overview videos and the chapter-video pipeline, English first. Next chapters wait for the Owner's go-ahead |
| SDLC baseline | `hygiene`, `code` and `release` pinned to CoreForge `v0.22.0`, blocking (`CF-DEC-004`); CI also runs the unit tests on Windows and macOS and a render smoke test on Linux |
| CLI | `init`, `config`, `doctor`, `narrate`, `podcast`, `render`, `build`, `validate`, `publish`, `compose`, `status`, `release`; settings from `mediaforge.toml`, `MEDIAFORGE_*` and the user's `config.toml` (`MF-DEC-013`) |
| Documentation site | `pages` workflow (CoreForge reusable Pages workflow): `docsite/` on the common template of the forge sites (Quarto; CoreForge `v0.25.1`, DesignForge `v0.16.1`; MF-DEC-016), 35 pages in Get started, Pipelines, Guides, Examples, Reference and Project; Configuration, Commands, Python API and the Project pages are generated at build time and rebuilt every six hours; old addresses redirect; deployed from `main` to <https://cesarcastrocuba.github.io/mediaforge/> |
| Architecture | Phase 1 decided by the Owner on 2026-12-11 (`MF-DEC-002` to `MF-DEC-009`); Chatterbox Multilingual (`MF-DEC-010`); podcast, media index and configuration (`MF-DEC-011` to `MF-DEC-013`); chapter videos with the book's figures (`MF-DEC-014`); any source repository (`MF-DEC-015`) |
| Voice | English reference recordings in the private recordings repository; the Owner's voice profile lives in his user configuration, never in a repository |
| Sources | Any Git repository with `mediaforge.yaml`, or a handbook with `book.yaml` (`MF-DEC-015`, approved 2026-12-17); `topic` videos cover one file. Only `sources.kind = "repository"` today |
| Chapter videos | `figure` scenes reveal the book's Graphviz figures with DiagramForge `0.5.0` (MF-DEC-014), with entrance effects (`output.figure_effects`). Solutions Architecture chapter 1: script approved in the book, video built and validated on the Owner's PC on 2026-12-17 (91.4 s), approved by the Owner, not published |
| Videos | The three overviews (Solutions, Software and Enterprise Architecture) built with `mediaforge build` and passed by `validate` on the Owner's PC; none published yet. Scripts in each book at `video/overview/script.md` |

## Next actions

1. With the Owner's go-ahead, `mediaforge publish --yes` for the three overviews and the chapter 1
   video (release assets, `media.lock.json`, podcast feed), then `mediaforge youtube --yes`
   (private, `MF-DEC-017`) once the Owner's Google OAuth client is set up, and each feed added once
   in Spotify for Creators.
2. The next chapter videos, in book order, when the Owner decides to go on.
3. HandbookForge decides how a book reads `media.lock.json` and serves the feed (Phase 3).
