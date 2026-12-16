# Command line

`mediaforge` follows the forge contract of CoreForge
([`docs/contract.md`](https://github.com/cesarcastrocuba/coreforge/blob/main/docs/contract.md)):
every command builds one result, prints one line per problem then a summary (or, with `--json`,
one `coreforge.result/v1` document), and exits `0` with no error, `1` when a check found an error
and `2` when the command could not run. `--verbose` also prints `info` lines.

`narrate`, `podcast` and `render` take book repositories as paths or as names under
`sources.books`, and `--kind` (default `trailer`) and `--root` (the folder with `mediaforge.toml`).

| Command | What it answers | Built on |
| --- | --- | --- |
| `mediaforge doctor` | Can this machine build? Which tool versions are installed? | `coreforge.doctor` with MediaForge's requirement list |
| `mediaforge status [--offline]` | Which CoreForge, DesignForge and DiagramForge releases this repository pins and which are installed; whether a newer release is out; the videos (none yet) | `coreforge.pins` |
| `mediaforge init [--root DIR] [--force]` | Writes a commented `mediaforge.toml` with every setting at its default | `mediaforge.config` |
| `mediaforge config [--root DIR]` | The settings in force and where each one comes from (default, user file, project file, environment, command line) | `mediaforge.config` |
| `mediaforge compose BOOK --narration DIR --out DIR [--kind KIND]` | Writes the HyperFrames project of a book video, sized and timed by `[output]` | `mediaforge.compose` |
| `mediaforge narrate BOOK... [--scenes N,M] [--seed N] [--allow-draft] [--no-mp3]` | Narrates each book's approved script with the voice profile, checks it with Whisper, narrates failing scenes again, exports the MP3 | `mediaforge.pipeline`, `tools/narrate` |
| `mediaforge podcast BOOK...` | Exports each narration as a podcast MP3 with the AI-voice note | `tools/narrate/podcast.py` |
| `mediaforge render BOOK...` | Composes and renders each narrated book: `video.mp4`, `poster.jpg`, `captions.vtt` | `mediaforge.compose`, HyperFrames, FFmpeg |
| `mediaforge release X.Y.Z [--notes FILE]` | Is this commit ready to tag `vX.Y.Z`, and what are its notes? | `coreforge.release.release_check` |

## Problem codes

| Code | Command | Severity |
| --- | --- | --- |
| `missing-required`, `missing-optional`, `version-too-old`, `version-unknown` | `doctor` | from CoreForge |
| `pin-not-exact` | `status` | error: a pin names a branch or a short commit |
| `pin-without-tag` | `status` | warning: a pin has no `# vX.Y.Z` comment |
| `pin-outdated` | `status` | info: a newer release of a pinned forge is out |
| `remote-unreachable` | `status` | warning: a remote could not be asked for its tags |
| `exists` | `init` | error: `mediaforge.toml` exists and `--force` was not given |
| `setting` | `config` | info: one setting, its value and its source |
| `no-voice`, `no-consent` | `config` | warning: `voice.reference` or `voice.consent` is not set |
| `missing-input`, `script-not-approved`, `bad-script` | `compose` | error |
| `bad-input`, `missing-tool`, `environment`, `narrate-failed` | `narrate` | error |
| `retake`, `check-failed` | `narrate` | warning: scenes still above `quality.max_wer`, or the check wrote no report |
| `missing-tool`, `missing-input`, `podcast-failed` | `podcast` | error |
| `bad-input`, `missing-tool`, `install-failed`, `render-failed` and the `compose` codes | `render` | error |
| `stale-lock` | `render` | info: a HyperFrames lock left by a killed render was removed |
| `version-invalid`, `version-mismatch`, `version-file-missing`, `changelog-missing`, `changelog-section-missing`, `tag-exists` | `release` | error, from CoreForge |

## Doctor requirements

Only what the skeleton uses: `git` (required), `uv` (optional) and the `coreforge` package. The
video engine, voices, subtitles and hardware each add their requirements once the Owner decides
them (Phase 1).
