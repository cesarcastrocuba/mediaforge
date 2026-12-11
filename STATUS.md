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
| Architecture | Phase 1 decided by the Owner on 2026-12-11 (`MF-DEC-002` to `MF-DEC-009`); the cloned-voice model awaits the blind test (`MF-DEC-003`) |
| Videos | None yet |

## Next actions

1. The Owner runs `sdlc/repo-settings.sh mediaforge` from CoreForge once the skeleton is merged,
   and sets GitHub Pages to deploy from GitHub Actions.
2. The Owner records about 5 minutes of reference voice (Spanish and English) in the private
   recordings repository (`MF-DEC-005`), then scores the Chatterbox and Qwen3-TTS blind test
   (`MF-DEC-003`).
3. DiagramForge: stable ids per node, edge and group in its SVG (phase D3), needed to animate
   diagrams (`MF-DEC-002`).
4. Phase 2: a one-chapter pilot, end to end, on the Owner's GPU (`MF-DEC-004`).
