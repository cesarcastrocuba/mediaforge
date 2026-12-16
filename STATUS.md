# Status

**This file is the single source of current status for MediaForge.** Decisions and their
rationale live only in [`docs/decisions.md`](docs/decisions.md).

**Updated:** 2026-12-16

| Item | State |
| --- | --- |
| Repository | Public, created by the Owner (`MF-DEC-001`) |
| Phase | 2, pilot: one overview video per handbook (trailers), English first |
| SDLC baseline | `hygiene`, `code` and `release` pinned to CoreForge `v0.19.0`, blocking (`CF-DEC-004`); CodeQL default setup and the `main` ruleset once the Owner runs CoreForge's `sdlc/repo-settings.sh mediaforge` |
| CLI | `mediaforge doctor`, `status`, `release` on `coreforge` `0.19.0`, locked with uv |
| Documentation site | `pages` workflow: `coreforge-docsite` with the DesignForge `0.8.0` site theme, deployed from `main` to <https://cesarcastrocuba.github.io/mediaforge/> |
| Architecture | Phase 1 decided by the Owner on 2026-12-11 (`MF-DEC-002` to `MF-DEC-009`); cloned voice: Chatterbox Multilingual, chosen by the blind test (`MF-DEC-010`) |
| Voice | English reference recordings (5.9 min) in the private recordings repository; blind test in `tools/voice-blindtest` |
| Videos | None published. Draft scripts of the three trailers in draft pull requests of the books (`video/trailer/script.md`); silent animatics reviewed by the Owner |

## Next actions

1. The Owner reviews the three trailer scripts in the books' draft pull requests (`MF-DEC-006`).
2. Narrate the approved scripts with Chatterbox on the Owner's GPU, render the scenes with
   HyperFrames and DesignForge tokens, then captions, `validate` and `publish` (`MF-DEC-002`,
   `MF-DEC-007`, `MF-DEC-008`).
3. HandbookForge decides where a video's files live in a book repository (Phase 3).
