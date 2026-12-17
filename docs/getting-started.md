# Getting started

This guide takes you from a fresh machine to a validated video of one book. MediaForge runs on
Windows, macOS and Linux; narration wants an NVIDIA GPU with 8 GB or more (MF-DEC-004) and falls
back to the CPU, much more slowly.

## 1. Install the tools

| Tool | Why | Install, for example |
| --- | --- | --- |
| Python 3.14 and [uv](https://docs.astral.sh/uv/) | MediaForge and the narration environments | `winget install astral-sh.uv`, `brew install uv` |
| Git | Book repositories, status and release checks | `winget install Git.Git` |
| FFmpeg | Loudness, poster, podcast MP3 | `winget install Gyan.FFmpeg`, `brew install ffmpeg` |
| Node.js 22.19 or newer and npm | HyperFrames, the renderer | `winget install OpenJS.NodeJS.LTS`, `brew install node` |
| Graphviz (optional) | The book's figures in chapter videos | `winget install Graphviz.Graphviz`, `brew install graphviz` |
| GitHub CLI (optional) | `publish` uploads to the book's release | `winget install GitHub.cli`, `brew install gh` |

## 2. Get MediaForge and the books

```bash
git clone https://github.com/cesarcastrocuba/mediaforge.git
git clone https://github.com/cesarcastrocuba/handbook-solutions-architecture.git
cd mediaforge
uv sync
```

Keep the book repositories side by side in one folder: MediaForge finds a book by its folder
name or by a word of it (`solutions` finds `handbook-solutions-architecture`).

## 3. Configure

```bash
uv run mediaforge init      # writes a commented mediaforge.toml with every default
```

Set at least these in `mediaforge.toml` (MF-DEC-013); it is ignored by Git, and you can keep the
same values in your user `config.toml` instead:

```toml
[sources]
books = "C:/GitHub"            # the folder that holds the book repositories

[voice]
reference = "C:/voice/en-02.wav"   # a clean WAV of your own voice, never in a public repository
consent = "My own voice, recorded for MediaForge."   # MediaForge does not narrate without it
```

Each setting can also come from `MEDIAFORGE_<SECTION>_<KEY>`, such as
`MEDIAFORGE_OUTPUT_FIGURE_EFFECTS=false`. `uv run mediaforge config` prints the settings in force
and where each one comes from. The PerTh watermark and the AI-voice note cannot be turned off.

## 4. Check the machine

```bash
uv run mediaforge doctor
```

It lists each tool and its version, the voice profile and the tools folder. Fix any error before
going on; a missing GPU or Graphviz is only a warning.

## 5. Build and validate a video

```bash
uv run mediaforge build solutions                                       # the book's overview
uv run mediaforge build solutions --video ch01-architecture-requirements  # a chapter video
uv run mediaforge validate solutions --video ch01-architecture-requirements
```

`build` narrates the approved script with your voice, checks every scene with Whisper (a scene
above `quality.max_wer` is narrated again), renders `video.mp4`, `poster.jpg` and `captions.vtt`
and exports the podcast MP3, under `<output.folder>/<book>/<video>/`. A second run reuses what
did not change. `validate` says whether the video is fit to publish: sums, freshness, word error
rate, duration, loudness, picture size and the AI-voice note.

To write a script of your own, see [the script format](script-format.md).

## 6. Publish (when you decide to)

```bash
uv run mediaforge publish solutions          # says what it would upload
uv run mediaforge publish solutions --yes    # uploads to the book's GitHub release
```

`publish` validates again, uploads the files to the book's release, and writes
`media.lock.json` and the podcast feed in the book repository ([`media.lock.json`](media-lock.md)).
Without `--yes` nothing leaves your machine.

## When something fails

- Every command explains its problems by code; [`docs/cli.md`](cli.md) lists them.
- A render that hangs after a killed run: `render` removes stale HyperFrames locks itself
  (`stale-lock`); run it again.
- A media player that holds `video.mp4` open makes the last step of `render` fail on Windows:
  close the player and run `build` again.
