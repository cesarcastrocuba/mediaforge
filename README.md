# MediaForge

The video product of the forges: one narrated, subtitled video per chapter of the handbooks, plus
an overview of each book, built reproducibly from the book repositories. Documentation site:
<https://cesarcastrocuba.github.io/mediaforge/>.

MediaForge is at **Phase 0**: the repository skeleton. The video pipeline arrives after the Owner
decides the architecture (Phase 1, one decision record per point) and a one-chapter pilot (Phase 2).
See [`STATUS.md`](STATUS.md).

## What lives here, and what does not

| Here (videos) | In CoreForge | In DesignForge | In DiagramForge | In each book |
| --- | --- | --- | --- | --- |
| The video pipeline, its CLI and its checks (from Phase 2) | SDLC baseline, forge contract (`doctor`, `status`, `release`), docs-site generator | Themes, tokens, fonts | Diagrams drawn as layered SVG | Chapters, and later each chapter's `video:` field |

## Using it

```bash
uv sync --extra dev
uv run mediaforge init            # write a commented mediaforge.toml (MF-DEC-013)
uv run mediaforge config          # the settings in force and where each one comes from
uv run mediaforge doctor          # can this machine make videos? tools and voice profile
uv run mediaforge status          # pinned and installed forge releases, newer releases, videos
uv run mediaforge release 0.1.0   # is this commit ready to tag v0.1.0?
uv run mediaforge narrate solutions   # narrate a book with your voice profile, check it, MP3
uv run mediaforge render solutions    # video.mp4, poster.jpg and captions.vtt
uv run mediaforge build solutions     # both in one go
uv run mediaforge validate solutions  # is it fit to publish?
uv run mediaforge publish solutions   # what would be uploaded; --yes uploads it
```

Every command prints text or, with `--json`, one `coreforge.result/v1` document, and exits `0`
(ok), `1` (a check found an error) or `2` (the command could not run). See
[`docs/cli.md`](docs/cli.md).

Nothing personal is written in the code: paths, the voice profile, picture and sound, quality limits,
theme and publishing come from options, `MEDIAFORGE_<SECTION>_<KEY>` variables, the project's
`mediaforge.toml` and the user's `config.toml`, highest first. The pilot's values are the defaults.
A voice profile needs `voice.consent`; the watermark and the AI-voice note cannot be turned off.

## Working here

Read [`AGENTS.md`](AGENTS.md) and [`CONTRIBUTING.md`](CONTRIBUTING.md). Run `make check` before
every pull request and `make full` before handoff. Decisions live in
[`docs/decisions.md`](docs/decisions.md).

## License

Code and workflows are MIT ([`LICENSE`](LICENSE)). Documentation is CC BY-SA 4.0, like the rest of
the project.
