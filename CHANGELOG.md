# Changelog

All notable changes to MediaForge are recorded here. The format follows Keep a Changelog; versions
use semantic versioning.

## [Unreleased]

### Added

- Phase 0 skeleton (`MF-DEC-001`): the CoreForge SDLC baseline (`hygiene`, `code` and `release`
  workflows pinned to CoreForge `v0.7.0`, CodeQL by default setup, Dependabot, `SECURITY.md`,
  `_typos.toml`, `.editorconfig`).
- The `mediaforge` Python package, managed with uv (`uv.lock`), and its CLI on the CoreForge forge
  contract: `doctor`, `status` and `release`, each with `--json` and exit codes 0/1/2.
- The documentation site: `site.toml` built by `coreforge-docsite` with the DesignForge `v0.3.0`
  site theme (`requirements-site.txt`), deployed from `main` by the `pages` workflow.
