# Changelog

All notable changes to MediaForge are recorded here. The format follows Keep a Changelog; versions
use semantic versioning.

## [Unreleased]

### Added

- The podcast feed follows Apple's guide (`MF-DEC-019`): episode titles are the subject's heading
  without the show's name or number (`publish.episode_title`), the number goes to `itunes:episode`,
  the overview is the trailer and the show is `serial` (`publish.podcast_type`). Episode, trailer
  and show descriptions are templates in `[publish]`. `mediaforge feed --write` rewrites the feeds
  from `media.lock.json` without uploading.

- `media.lock.json` keeps optional `links` (`feed`, `spotify`, `apple`, `youtube`) that the book
  site shows beside the overview (HandbookForge `HF-DEC-021`). `publish` sets `feed`, every later
  write keeps them, and `mediaforge links BOOK --spotify URL` sets the others once the owner has
  registered the feed or made the playlist public.
- `publish` copies each video's captions next to its script (`video/<folder>/captions.vtt`), so the
  book site can show them from its own address.

### Changed

- Feeds written from this version change every episode title: run `mediaforge feed --write` and
  commit the feed. Set `publish.episode_title` to keep another format.

- DiagramForge v0.9.0 (`5d40f8d`), whose cards can be drawn with their parts.

### Fixed

- `mediaforge youtube` also stops at once when YouTube says the channel's daily upload limit is
  reached (`upload-limit`), instead of trying every remaining video (a new channel took 10 uploads
  on its first day and refused 9 more).
- `narrate` drops a short sound of up to 0.15 s (was 0.1 s) that a pause of 0.3 s or more parts from
  the words at a take's edge. A card-format chapter kept one of 0.11 s after "Think about it.", heard
  as the voice fading out and coming back. Every narration is generated again.

### Added

- `mediaforge youtube --video all` uploads every published video not yet on YouTube, overview
  first, at most `--limit` a run (19 by default: a full upload costs 501 of the 10,000 daily quota
  units), and stops at once when YouTube says the quota is spent.
- `mediaforge feed` checks each podcast feed against Spotify's Podcast Delivery Specification and
  Apple Podcasts (author, owner email, cover, episodes with guid, date and MP3) and gives the address
  to register once (`MF-DEC-018`); `--online` also fetches the pushed feed, the cover (square,
  1400 to 3000 px) and the audio. New setting `publish.podcast_feed_url`.
- A `card` scene shows one of the source's reference cards, a DiagramForge card drawn with its
  parts (`<g data-part>`, DiagramForge 0.9.0), and reveals each part as the narration names it
  (`- card:` and `- reveal:`, as in a figure scene). Cards are read from `cards.folder` and
  `cards.file` in `mediaforge.yaml` (`cards/{name}.svg` by default; a handbook's built
  `_site/handbook-render/cards/web/{name}-landscape-light.svg`). The camera moves in on each step's parts as they appear,
  so their text can be read, and back out to the whole card before the scene ends. Changing `compose.py` or the new `card.py` renders every
  video again.
- `mediaforge youtube` uploads a published video to the user's YouTube channel through the YouTube
  Data API v3 (`MF-DEC-017`): the release's own `video.mp4` (checked against `media.lock.json`),
  `youtube.txt` as description, `captions.vtt` as captions, `poster.jpg` as thumbnail and an
  optional playlist, `private` by default. It writes the address to `media.lock.json` and never
  uploads a video twice; without `--yes` it only says what it would do. New settings
  `publish.youtube_client`, `youtube_token`, `youtube_privacy`, `youtube_playlist`,
  `youtube_category` and `youtube_synthetic`; `publish.youtube_channel` now refuses an upload signed
  in to another channel. No new dependency.
- `publish` draws the podcast cover with DesignForge (`designforge.social.podcast_cover`, style
  chosen by the Owner 2026-12-23) at `publish.podcast_cover` (default `podcast/cover.png`) in the
  source repository, and the feed points at it (`itunes:image` and RSS `image`) unless
  `publish.podcast_image` is set. New setting `publish.podcast_subtitle` (default empty). The feed's `itunes:owner` now carries `itunes:name` (the author), and `feed-incomplete`
  also asks for `publish.owner_email`, where Spotify sends its ownership code. DesignForge `0.17.0`
  with its `images` extra (Pillow).
- `publish`: `youtube.txt` lists the video's chapters (`0:00 Introduction`, then the script's scene
  headings on the video's clock), kept to YouTube's rules: three chapters or more, each 10 seconds
  or longer. The first chapter's name is `publish.youtube_intro` (default "Introduction").

### Fixed

- A figure or list scene no longer stays empty while the narration talks about it (the chapter 4
  video: Figure 4.4 stayed empty for 16 s). The first item or figure part appears with its scene when
  its cue comes more than 6 s in, and `late_starts` names such scenes: `narrate` refuses them before
  spending GPU time, and `compose` and `validate` warn (`late-start`). The script should name the
  first part within its first 15 spoken words.
- `narrate` drops a mouth click at either end of a take: a sound of 0.1 s or less that 0.3 s of
  silence parts from the words, however loud or voiced (the chapter 4 video kept one, 0.05 s long,
  at a join). The narration cache key includes the tool, so the next `build` of each video narrates
  it again.

### Changed

- Neutral defaults, as MediaForge is a product for any source (Owner 2026-12-23): `brand.series` is
  empty by default (it was "The Architecture Handbooks"), and the opening scene and the podcast
  cover leave the line out when it is empty. To keep the previous look, set
  `[brand] series = "The Architecture Handbooks"` in your `mediaforge.toml`.

### Fixed

- Site: DesignForge `v0.16.2`, so the feature cards on the home take the full width and a code block without a language reads in the dark scheme.

### Changed

- Site: the common template of the forge sites (MF-DEC-016): Quarto in three columns, built by
  `docsite/` (`python -m docsite fetch-project|build|check`, then `quarto render _docsite`) on
  CoreForge `v0.25.1` (`coreforge.sitebuild`) and DesignForge `v0.16.1`, instead of `site.toml`.
  35 pages in six sections: Get started (what MediaForge is, install, quickstart, the pipeline,
  sources, configuration, FAQ, troubleshooting), Pipelines (overview videos, chapter videos,
  podcast), Guides (use your own repository, write a script, publish), Examples (the published
  scripts), Reference (commands, script format, `media.lock.json`, Python API, dependencies,
  glossary) and Project. The getting-started guide is cut by its headings into Install, Quickstart,
  a guide and Troubleshooting; Configuration, Commands and Python API are read from the package;
  the site rebuilds every six hours. The old addresses (`getting-started.html`, `cli.html`,
  `script-format.html`, `sources.html`, `media-lock.html` and the project pages) redirect.
- CoreForge `v0.25.1`.
- DesignForge `v0.14.0` (`84a4e68`: poster component and the viewer's section preview), the version the CoreForge registry sets next (`coreforge repin`).
- CoreForge `v0.23.0`, DesignForge `v0.13.2` and DiagramForge `v0.7.0`, the versions the CoreForge registry sets (`coreforge repin`, CoreForge `CF-DEC-016`).
- Site: the common top bar (DesignForge `DF-DEC-009`): the home leaves the navbar, "Getting started"
  is the top-level Get started, a Forges menu (every site of the family) replaces the Forge
  Platform link, and the footer names the documentation licence (CC BY-SA 4.0) and ends with the
  family line. Pins CoreForge `v0.22.0` and DesignForge `v0.12.1`.

### Added

- Any source repository, not only a handbook (MF-DEC-015): a repository describes itself in
  `mediaforge.yaml` (`title`, `summary`, `site`, `repository`, `language`, `figures.folder`,
  `figures.style`); without it a handbook's `book.yaml` is read as before. `mediaforge.source`
  reads both; `compose`, figure scenes, the video cache key, the repository search and `publish`
  use it. A `topic` video covers one file of any repository (`subject.source`). Figure captions
  come from the image named after the figure in any folder, `.png` or `.svg`.
- `sources.kind` (only `repository` today; any other value is refused) and
  `sources.repositories`, the folder of the source repositories.
- `docs/sources.md` (Sources in the site's Guides menu): the reference of the source descriptor.

### Fixed

- The pipeline tests no longer read the user's own `config.toml` (`APPDATA`, `XDG_CONFIG_HOME`).

### Changed

- `sources.books` is now `sources.repositories`; the old name, in files and in
  `MEDIAFORGE_SOURCES_BOOKS`, still works. Messages say "source" instead of "book".
- README, guides, site and social card describe MediaForge as narrated videos of documentation
  repositories (handbooks, documents, courses, projects).

## [0.2.0] - 2026-12-17

The first tagged release: it also carries everything listed under 0.1.0, which was never tagged.

### Added

- Documentation: a getting-started guide (`docs/getting-started.md`) and the video script format
  (`docs/script-format.md`: front matter, scenes, layouts, items and cues, figure scenes and
  `output.figure_effects`), both on the documentation site, which also gets a link-preview card
  (`assets/og-image.png`, drawn with `python -m designforge.social`).

- Chapter videos with the book's own figures (MF-DEC-014): a `figure` scene
  (`- figure: <source name>`, `- reveal: a b @cue | c @cue`) draws one of the book's Graphviz
  figures from `assets/diagrams/src/` with DiagramForge, in the book's house style with larger
  text, and reveals its parts as the narration names them; an edge comes with its later end, the
  newest node glows briefly and the caption is the figure's number and title from the chapter. In
  a chapter or appendix video the title scene shows the chapter's heading. Unknown parts or
  figures are reported by `compose` with the names the figure has.
- CoreForge `v0.20.1` everywhere it is pinned (its registry lists DiagramForge in MediaForge's stack).
- DiagramForge `v0.5.0` is a dependency (`diagramforge.reveal`, `diagramforge.graphviz.svg`);
  `doctor` checks Graphviz's `dot` (optional: only `figure` scenes need it).
- Figure entrances: a node pops in with a small overshoot and glows, an edge draws its line from
  tail to head and then shows its arrowhead, and parts that come in on the same step follow each
  other by 0.15 s. `output.figure_effects = false` (or `MEDIAFORGE_OUTPUT_FIGURE_EFFECTS=false`)
  turns them off: each part then simply fades in at its step's time.
- Boolean settings read from environment variables accept true/false, 1/0, yes/no and on/off.

### Fixed

- Figures were drawn whole from the start of their scene in the rendered video: HyperFrames seeks
  CSS animations on SVG elements on the video's clock, not the clip's. The figure's delays are now
  written on the video's clock and paused until the render seeks them.
- `narrate` drops a breath the voice model adds after a take's last word even when it is as loud
  as speech: a noise-like sound of at most 0.6 s after at least 0.3 s of silence is cut (the
  chapter 1 video ended on a 0.35 s breath at speech level).

### Changed

- CoreForge `v0.20.0` and DesignForge `v0.9.3` everywhere they are pinned: the documentation site
  gets the shared hero, breadcrumbs, search, "On this page", the 404 page and the shared motion.
- The README says what MediaForge does now instead of describing the Phase 0 skeleton.

## [0.1.0] - 2026-12-16

### Changed

- The pilot's trailer is the book's overview (MF-DEC-012): scripts live in `video/overview/` and
  every script says what it covers in its front matter, `subject.kind` (`overview`, `chapter`,
  `appendix`, `case`, `document`) with `subject.source` or `subject.companion`; `compose`,
  `narrate` and `render` refuse a script without it. `--kind` is now `--video` (the script's folder
  under `video/`, default `overview`), and each video's files go to
  `<output.folder>/<book>/<video>/`, so one book can have many videos. `narrate.py --out` is that
  folder.

### Removed

- `tools/narrate/run.ps1` and `tools/render/run.ps1` (Windows only, with the Owner's paths): use
  `mediaforge narrate` and `mediaforge render`.

### Fixed

- Captions share a sentence's words evenly among cues and lines (at most two lines of 42
  characters), so no cue or line is left with one word ("forgotten." alone for 0.7 s in the
  Owner's first end-to-end run).
- `voice.model_revision` defaults to `5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18`, the Chatterbox
  weights of the Owner's approved narrations, instead of `main`.
- `validate --verbose` says what it checked for each video; `podcast.py` says that the loudness it
  prints is measured before normalization.
- `mediaforge compose`: an `output.width` other than 1920 kept the 1920-pixel layout, so scenes
  overflowed the picture; the scenes are now zoomed to the output size.
- `mediaforge compose`: an on-screen item appears when its own cue is spoken, even before the
  cue of the item to its left (it waited for it, leaving a slide empty for 12 s); only items
  without a spoken cue keep reading order. The root carries `data-no-timeline`, which HyperFrames'
  lint asks of a CSS-animated composition (`missing_timeline_registry`). `mediaforge render` clears HyperFrames browser
  install locks left by a killed render, which made every later render hang silently.
- `mediaforge compose`: the narration starts after 1.2 s of title instead of on the first frame,
  and the project carries `captions.vtt` moved to the video's clock; `tools/render` uses those
  captions and deletes the intermediate `render.mp4`.
- `tools/narrate`: a take far shorter or longer than its text (0.035 to 0.16 s per character) is
  generated again with another seed, up to three attempts; on the Owner's run one two-sentence take
  came out as 0.12 s of audio.
- `tools/narrate`: no small noise at sentence joins. The model often adds a short breath or mouth
  click (2 to 4 kHz) after the last word; trimming now finds the speech in 10 ms frames and leaves
  out a sound at either end of a take that lasts 0.25 s or less, is 15 dB or more below the
  loudest frame and sounds like noise (spectral flatness above 0.08 or centroid above 1.5 kHz,
  so a quiet final syllable stays; any such sound 28 dB or more below is dropped), and keeps at
  most 0.12 s after the last word (was 0.22 s).
- `tools/narrate`: joins between sentences sound natural. Sentences are generated in takes of up to
  220 characters instead of one by one, so intonation carries across them; trimming keeps breath
  and the decay of the last word (relative floor, 0.08 s before and 0.22 s after); each take is
  levelled and faded; pauses follow the punctuation and vary slightly with the seed.
- `tools/narrate`: `check.py` no longer counts writing differences as speech errors: numbers in
  digits, British against American spelling and split compounds ("code base") are normalized
  before the word error rate. On the first real run they flagged five of the six retakes.
- `tools/voice-blindtest`: pins `av==16.0.1` in the whisper environment; faster-whisper 1.2.1 passes
  `metadata_errors` to `av.open`, which PyAV 19 rejects.
- `tools/voice-blindtest`: pins `setuptools==80.9.0` in the Chatterbox environment, because the PerTh
  watermark (`resemble-perth` 1.0.1) imports `pkg_resources`, which setuptools 81 removed; `run.ps1`
  now checks for uv first and refreshes existing environments when a pin changes.

### Added

- `mediaforge publish BOOK... [--yes]` (MF-DEC-008, MF-DEC-011, MF-DEC-012): validates, uploads the
  MP4, poster, captions and MP3 as `<language>-<video>` assets of the book's GitHub release with the
  GitHub CLI, writes the video's entry in the book's `media.lock.json` (with sizes and publication
  time), the language's podcast feed and a YouTube description. Without `--yes` nothing is
  uploaded. New `[publish]` settings: `release`, `author`, `owner_email`, `podcast_image`,
  `podcast_category`; `podcast_feed` is the feed's path in the book repository.
- `tools/render/smoke.py`: a whole video without voice or GPU (synthetic narration, HyperFrames
  render, `validate`); CI runs it on Linux, and the unit tests on Windows and macOS too.
- `mediaforge validate BOOK...` (MF-DEC-007): files and their SHA-256 in `manifest.json` (which
  `render` now writes, with the script's commit), the video up to date with its inputs, word error
  rate, duration against `target_seconds` (`quality.duration_tolerance`), loudness and true peak,
  picture size, the order of scenes, sentences, words and captions, and the AI-voice note in the
  closing scene and the MP3 tags.
- `brand.series` (the line above the title in the opening scene) and `publish.disclosure` are used
  by `compose` instead of fixed text. The default disclosure is the closing scene's sentence of the
  pilot ("Narrated with a voice generated by artificial intelligence from the author's own."), now
  also the MP3 comment.
- Word-timed captions (MF-DEC-007): `check.py` transcribes with word times, gives every script
  word the time Whisper heard it (`words` in `timings.json`), moves sentence times onto them and
  cues `captions.vtt` on words; `compose` uses those words for the video's captions, and the scene
  items revealed on sentence cues follow the heard times too.
- `mediaforge.media`: the `media.lock.json` index of a repository's published videos (entries by
  `<language>/<video>`, subject, release URLs, SHA-256 sums, script commit), with its checks;
  `docs/media-lock.md` describes it for HandbookForge and DocForge.
- `mediaforge narrate`, `render` and `build` skip a narration or video whose inputs did not change
  (`narration.key`, `video.key`: SHA-256 of what each depends on); `--force` makes it again.
- `voice.model_revision`: `narrate.py --revision` loads the Chatterbox weights at that commit of the
  model repository and records the commit used in `metrics.json`; `narrate` warns while it is
  `main`.
- `mediaforge build BOOK...`: narration, MP3 and video in one command (`--no-narrate` renders the
  narration already there). `mediaforge doctor` checks FFmpeg, Node.js 22.19+, npm, uv and an
  NVIDIA GPU (optional), the voice profile and the tools folder.
- `mediaforge narrate`, `podcast` and `render`: the narration, MP3 and video of one or more books
  on Windows, Linux or macOS, with the settings of `mediaforge.toml` (voice profile, book folder,
  output folder, sizes, loudness, quality) instead of paths written in scripts. `narrate` refuses
  to run without `voice.reference` and `voice.consent`, keeps its environments in the user's cache
  folder and narrates again, with the next seed, the scenes Whisper finds above `quality.max_wer`.
  `tools/narrate/narrate.py` takes `--language`; `podcast.py` takes the loudness, bit rate and
  AI-voice comment.
- Settings (`MF-DEC-013`): `mediaforge.toml`, `MEDIAFORGE_<SECTION>_<KEY>` variables and the user's
  `config.toml`, with the pilot's values as defaults; `mediaforge init` writes a commented file and
  `mediaforge config` shows each setting and its source. `compose` takes picture size, frame rate,
  intro, closing and scene lead from `[output]`. Unknown or mistyped settings are refused.
- `mediaforge compose`: writes the HyperFrames project of a book video from its approved script,
  `book.yaml` and narration: one scene per script scene (layouts `title`, `statement`, `list`,
  `diagram` as columns, flow or boxes, and `closing`), styled from the DesignForge theme tokens
  with the Inter fonts, on-screen items from the scene's `screen:` bullet appearing when their cue
  word is spoken, and plain CSS animations (no GSAP). DesignForge v0.8.0 becomes a dependency.
- `tools/render`: HyperFrames 0.10.46 pinned with its lock file, and `run.ps1` to compose, render,
  normalize loudness (-16 LUFS), extract the poster and copy the captions per book.
- `mediaforge.script` (moved from `tools/narrate/scriptmd.py`): the script reader is shared by the
  package and the narration tool.
- `tools/narrate`: `podcast.py` exports each narration as `narration.mp3` for podcasts with FFmpeg
  (a gentle 3:1 speech compressor, then two-pass `loudnorm` to -16 LUFS and -1.5 dBTP true peak,
  mono 96 kbit/s at 44.1 kHz, ID3 title and a note that the voice is AI-generated); `run.ps1` runs
  it when FFmpeg is installed.
- `tools/narrate`: narrates an approved video script (`video/<kind>/script.md` in a book) with the
  Owner's cloned voice (Chatterbox, `MF-DEC-010`) on the Owner's GPU: one take per sentence,
  trimmed and joined with fixed pauses, `narration.wav`, per-scene files, `timings.json` and
  WebVTT captions from the script text; faster-whisper checks each scene's word error rate and
  lists scenes to retake (`--scenes N --seed M`). Reuses the blind test's pins and error rate.
- `tools/voice-blindtest`: the cloned-voice blind test of `MF-DEC-003` for the Owner's Windows GPU
  (`MF-DEC-004`): Chatterbox Multilingual and Qwen3-TTS each in its own pinned environment, three
  trailer passages, random A/B labels, a scores sheet, faster-whisper word error rate, GPU time
  per minute of audio and peak VRAM. Nothing it generates is committed (`MF-DEC-005`).

### Changed

- The documentation checks (`PLAT-DEC-008`): the hygiene "Documentation"
  job (report-only for a week), `doc-currency.toml`, generated versions, links and test blocks in
  `CONTRIBUTING.md` and a Documentation line in the pull request template.

### Changed

- Pins CoreForge v0.19.0 (`c4ab4f0`: security tests, blocking architecture and coverage checks, `PLAT-DEC-007`) where used; the generated blocks are refreshed. The code tier measures coverage (floor 90 %); releases attach a CycloneDX SBOM and attestations.
- Pins CoreForge v0.17.0 (`5e2e9eb`, testing strategy `PLAT-DEC-007`) where used; the CONTRIBUTING stack table is regenerated.
- Pins CoreForge v0.16.0 (`238e733`) and DesignForge v0.8.0 (`f9650df`) where used; the CONTRIBUTING stack table is regenerated.
- Pins CoreForge v0.15.0 (`7151176`), DesignForge v0.7.0 (`f375aff`) and DiagramForge v0.3.0 (`541d133`) where used; the CONTRIBUTING stack table is regenerated.
- Pins CoreForge v0.14.0 (`52c4c12`) and DesignForge v0.6.0 (`47f8503`) where used; the CONTRIBUTING stack table is regenerated.
- Shared stack: CoreForge 0.13.1 (`8b214ad`, registry with DiagramForge 0.2.0) where pinned; the
  generated stack block in `CONTRIBUTING.md` follows.
- Shared stack: CoreForge 0.13.0 and DesignForge 0.5.0 (no CoreForge commit of its own,
  DesignForge `DF-DEC-004`) where used; the generated stack block in `CONTRIBUTING.md` follows.
- Shared stack (CoreForge `CF-DEC-008`, `CF-DEC-009`): Python 3.14, CoreForge 0.12.1 and the
  forge releases of CoreForge's registry; `CONTRIBUTING.md` carries the generated stack block
  (`coreforge stack-docs --write`) that the hygiene check verifies; Dependabot leaves forge pins
  to the alignment pull requests.

### Added

- Phase 1 architecture decisions `MF-DEC-002` to `MF-DEC-009`: video engine, cloned voice,
  hardware, voice recordings, scripts, format and subtitles, hosting and avatar. No code yet; no
  published video changes.
- Phase 0 skeleton (`MF-DEC-001`): the CoreForge SDLC baseline (`hygiene`, `code` and `release`
  workflows pinned to CoreForge `v0.7.0`, CodeQL by default setup, Dependabot, `SECURITY.md`,
  `_typos.toml`, `.editorconfig`).
- The `mediaforge` Python package, managed with uv (`uv.lock`), and its CLI on the CoreForge forge
  contract: `doctor`, `status` and `release`, each with `--json` and exit codes 0/1/2.
- The documentation site: `site.toml` built by `coreforge-docsite` with the DesignForge `v0.3.0`
  site theme (`requirements-site.txt`), deployed from `main` by the `pages` workflow.
