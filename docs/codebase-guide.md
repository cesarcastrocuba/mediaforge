# Codebase guide

Where each part of MediaForge lives and which tests cover it.

| Path | What it is | Tests |
| --- | --- | --- |
| `src/mediaforge/cli.py` | The `mediaforge` command and its subcommands | `tests/test_cli.py` |
| `src/mediaforge/config.py` | Settings and where each comes from | `tests/test_config.py` |
| `src/mediaforge/source.py` | Finding and reading source repositories | `tests/test_source.py` |
| `src/mediaforge/script.py` | Reading a script and timing its captions | `tests/test_pipeline.py` |
| `src/mediaforge/compose.py` | The HyperFrames page of a video | `tests/test_compose.py` |
| `src/mediaforge/figure.py` | A figure revealed part by part | `tests/test_figure.py` |
| `src/mediaforge/pipeline.py` | `narrate`, `podcast` and `render` | `tests/test_pipeline.py`, `tests/test_narrate.py` |
| `src/mediaforge/validate.py` | Is a video fit to publish | `tests/test_validate.py` |
| `src/mediaforge/publish.py`, `media.py` | Release upload, `media.lock.json`, podcast feed | `tests/test_publish.py`, `tests/test_media.py` |
| `src/mediaforge/doctor.py`, `status.py`, `release.py` | The forge contract | `tests/test_cli.py` |
| `tools/narrate/` | Narration, Whisper check and MP3, in their own environment | `tests/test_narrate.py` |
| `tools/render/` | HyperFrames, pinned in `package-lock.json`, and a render smoke test | the CI render smoke test |
| `tools/voice-blindtest/` | The blind test that chose the voice (`MF-DEC-003`, `MF-DEC-010`) | `tests/test_voice_blindtest.py` |
| `docsite/` | This site's builder (`python -m docsite build`) | `tests/test_site_builder.py` |
| `docs/` | The pages of this site written by hand | `python -m docsite check` |

## Conventions

- Every command builds one CoreForge result and exits 0, 1 or 2.
- A public function has a docstring whose first line says what it does; the
  [Python API](reference/python-api.qmd) page is built from them.
- Ruff, mypy (strict) and pytest run in `make check`.
