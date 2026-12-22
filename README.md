# MediaForge

The video product of the forges: short narrated videos and podcast episodes of the content of any
Git repository, built reproducibly from that repository with the author's own cloned voice.

You write a short script next to your content, approve it in a pull request, and MediaForge turns
it into a narrated, captioned MP4, a poster and a podcast MP3. It checks them and publishes them to
the repository's GitHub release, with a `media.lock.json` index and a podcast feed. A repository
takes part by holding scripts at `video/<folder>/script.md` and describing itself in a small
`mediaforge.yaml` ([sources](docs/sources.md), MF-DEC-015). A video can cover the whole repository
(`overview`) or one part of it: a chapter, an appendix, a topic, a case or a document. Its scenes can
reveal the repository's own Graphviz figures part by part as the narration names them.

For example, a handbook gets an overview video and one short video per chapter; a course gets a
video per lesson; a project gets a walkthrough of its architecture. The forges' handbooks are the
first users, and their `book.yaml` works as it is, with no `mediaforge.yaml`.

MediaForge runs on Windows, macOS and Linux; narration wants an NVIDIA GPU. Start with
[the getting-started guide](docs/getting-started.md); scripts follow
[the script format](docs/script-format.md). See [`STATUS.md`](STATUS.md) for where the project
stands.

## What lives here, and what does not

| Here (videos) | In CoreForge | In DesignForge | In DiagramForge | In each source repository |
| --- | --- | --- | --- | --- |
| The video pipeline, its CLI and its checks | SDLC baseline, forge contract (`doctor`, `status`, `release`), site builder (`coreforge.sitebuild`) | Themes, tokens, fonts, the site template | Diagrams drawn as layered SVG; a figure revealed step by step (`diagramforge.reveal`) | `mediaforge.yaml` or `book.yaml`, the content and its video scripts (`video/<folder>/script.md`), `media.lock.json` |

## Using it

```bash
uv sync --extra dev
uv run mediaforge init            # write a commented mediaforge.toml (MF-DEC-013)
uv run mediaforge config          # the settings in force and where each one comes from
uv run mediaforge doctor          # can this machine make videos? tools and voice profile
uv run mediaforge status          # pinned and installed forge releases, newer releases, videos
uv run mediaforge release 0.2.0   # is this commit ready to tag v0.2.0?
uv run mediaforge narrate solutions   # narrate a source's script with your voice profile, check it, MP3
uv run mediaforge render solutions    # video.mp4, poster.jpg and captions.vtt
uv run mediaforge build solutions     # both in one go
uv run mediaforge build solutions --video ch01-architecture-requirements  # a chapter video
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
