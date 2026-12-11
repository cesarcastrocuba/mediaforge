# Status

**This file is the single source of current status for MediaForge.** Decisions and their
rationale live only in [`docs/decisions.md`](docs/decisions.md).

**Updated:** 2026-12-11

| Item | State |
| --- | --- |
| Repository | Public, created by the Owner (`MF-DEC-001`) |
| Phase | 0, skeleton: SDLC baseline, CLI, documentation site |
| SDLC baseline | `hygiene`, `code` and `release` pinned to CoreForge `v0.7.0`, blocking (`CF-DEC-004`); CodeQL default setup and the `main` ruleset once the Owner runs CoreForge's `sdlc/repo-settings.sh mediaforge` |
| CLI | `mediaforge doctor`, `status`, `release` on `coreforge` `0.7.0`, locked with uv |
| Documentation site | `pages` workflow: `coreforge-docsite` with the DesignForge `0.3.0` site theme, deployed from `main` to <https://cesarcastrocuba.github.io/mediaforge/> |
| Videos | None yet |

## Next actions

1. The Owner runs `sdlc/repo-settings.sh mediaforge` from CoreForge once the skeleton is merged,
   and sets GitHub Pages to deploy from GitHub Actions.
2. Phase 1: one decision record per architecture point, each decided by the Owner before any code.
3. Phase 2: a one-chapter pilot, end to end.
