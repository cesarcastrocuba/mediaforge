# Architecture

MediaForge is a Python command line that drives external tools. It keeps no state of its own: every
output is computed from a source repository, the settings and the tools, and keyed by a hash of
what it depends on.

## The modules

```text
cli ──► config (settings)            source (find and read a source repository)
  │                                      │
  ├─► pipeline ──► script (read and time a script)
  │      │         compose ──► figure (DiagramForge reveal) ──► HyperFrames page
  │      │         tools/narrate (Chatterbox, Whisper, MP3, in its own environment)
  │      │         tools/render (HyperFrames, Node.js)
  ├─► validate (files, sums, WER, loudness, duration)
  ├─► publish ──► media (media.lock.json, podcast feed), GitHub CLI
  └─► doctor, status, release (CoreForge forge contract)
```

- `config` reads the settings, highest first: command-line options, `MEDIAFORGE_<SECTION>_<KEY>`,
  the project's `mediaforge.toml`, the user's `config.toml` (`MF-DEC-013`).
- `source` finds a repository by path or name under `sources.repositories` and reads its
  descriptor (`MF-DEC-015`).
- `pipeline` runs `narrate`, `podcast` and `render`. Narration runs in `tools/narrate`, in an
  environment of its own, so the heavy speech models stay out of the package.
- `compose` writes one HTML page of scenes styled with DesignForge tokens; HyperFrames renders it
  deterministically to MP4 (`MF-DEC-002`).
- `validate` and `publish` close the loop: nothing is uploaded that does not pass, and nothing
  leaves the machine without `--yes`.

## Boundaries

- Book content stays in the books; anything generic goes to CoreForge, DesignForge or DiagramForge
  (`AGENTS.md`). MediaForge pins each by a released commit.
- Voice recordings, voice models and outputs are never committed (`MF-DEC-005`).
- Commands follow CoreForge's forge contract: one result, exit codes 0, 1 and 2, `--json`.
