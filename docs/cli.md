# Command line

`mediaforge` follows the forge contract of CoreForge
([`docs/contract.md`](https://github.com/cesarcastrocuba/coreforge/blob/main/docs/contract.md)):
every command builds one result, prints one line per problem then a summary (or, with `--json`,
one `coreforge.result/v1` document), and exits `0` with no error, `1` when a check found an error
and `2` when the command could not run. `--verbose` also prints `info` lines.

`narrate`, `podcast` and `render` take source repositories (MF-DEC-015: a repository with
`mediaforge.yaml`, or a handbook with `book.yaml`) as paths or as names under
`sources.repositories` (the old name `sources.books` still works), and `--video`, the script's folder under `video/` (default `overview`;
a chapter's file stem, `cases/<slug>` or `documents/<slug>`), and `--root` (the folder with `mediaforge.toml`).
A narration or video is made again only when what it depends on changed: `narration.key` and
`video.key` next to it hold a SHA-256 of the script, the reference recording, the voice and
quality settings and the tool code (narration), or of the script, the descriptor (`mediaforge.yaml` or `book.yaml`), the narration, the
`[output]` settings, the composer and the HyperFrames lock (video); a chapter video also hashes
its chapter, the Graphviz sources of its `figure` scenes, the book's figure style and the
DiagramForge version. A `figure` scene needs Graphviz (`dot`) on the machine that renders;
`doctor` says whether it is there. `render` also writes
`manifest.json`: the SHA-256 of `video.mp4`, `poster.jpg`, `captions.vtt` and `narration.mp3`,
the script's path and its last commit.

`validate` allows 1 LU around `output.loudness`, 0.5 dB above `output.true_peak`, and
`quality.duration_tolerance` (25 %) around the script's `target_seconds`.

| Command | What it answers | Built on |
| --- | --- | --- |
| `mediaforge doctor [--root DIR]` | Can this machine make videos? Tools and versions, the voice profile, the tools folder | `coreforge.doctor` with MediaForge's requirement list |
| `mediaforge status [--offline]` | Which CoreForge, DesignForge and DiagramForge releases this repository pins and which are installed; whether a newer release is out; the videos (none yet) | `coreforge.pins` |
| `mediaforge init [--root DIR] [--force]` | Writes a commented `mediaforge.toml` with every setting at its default | `mediaforge.config` |
| `mediaforge config [--root DIR]` | The settings in force and where each one comes from (default, user file, project file, environment, command line) | `mediaforge.config` |
| `mediaforge compose BOOK --narration DIR --out DIR [--video FOLDER]` | Writes the HyperFrames project of a book video, sized and timed by `[output]` | `mediaforge.compose` |
| `mediaforge narrate BOOK... [--scenes N,M] [--seed N] [--allow-draft] [--no-mp3] [--force]` | Narrates each book's approved script with the voice profile, checks it with Whisper, narrates failing scenes again, exports the MP3 | `mediaforge.pipeline`, `tools/narrate` |
| `mediaforge build BOOK... [--no-narrate] [--force]` | `narrate` then `render`; a book whose narration failed is not rendered | `mediaforge.pipeline` |
| `mediaforge validate BOOK...` | Is each rendered video fit to publish? Files and `manifest.json` sums, up to date, word error rate, duration, loudness, picture size, order of scenes, words and captions, the AI-voice note | `mediaforge.validate`, FFmpeg |
| `mediaforge publish BOOK... [--yes]` | Validates, then uploads the MP4, poster, captions and MP3 to the book's GitHub release (`gh`, `publish.release`, default the latest), and writes `media.lock.json` and the podcast feed in the book repository and `youtube.txt` next to the video. Without `--yes` it only says what it would upload | `mediaforge.publish`, `mediaforge.media`, GitHub CLI |
| `mediaforge youtube BOOK... [--video all] [--limit N] [--yes] [--privacy P] [--playlist ID]` | Uploads a published video (with `--video all`, every one not on YouTube yet, at most `--limit`, default 19 a run) to your YouTube channel, `private` by default (`publish.youtube_privacy`), with `youtube.txt` as description, its captions and poster, and writes its address to `media.lock.json`. Signs in with your Google OAuth client (`publish.youtube_client`). Without `--yes` it only says what it would upload | `mediaforge.youtube`, YouTube Data API v3 |
| `mediaforge links BOOK... [--spotify URL] [--apple URL] [--youtube URL] [--feed URL]` | Sets the links of `media.lock.json` shown beside the overview (an empty value removes one); `publish` sets `feed` itself | `mediaforge.publish`, `mediaforge.media` |
| `mediaforge feed BOOK... [--online]` | Checks each language's podcast feed in the source repository against what Spotify and Apple Podcasts require and gives the address to register once (`publish.podcast_feed_url`, default the committed file on GitHub). `--online` also fetches the feed, its cover and the newest episode's audio at their addresses | `mediaforge.feed` |
| `mediaforge podcast BOOK...` | Exports each narration as a podcast MP3 with the AI-voice note | `tools/narrate/podcast.py` |
| `mediaforge render BOOK... [--force]` | Composes and renders each narrated book: `video.mp4`, `poster.jpg`, `captions.vtt` | `mediaforge.compose`, HyperFrames, FFmpeg |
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
| `missing-input`, `script-not-approved`, `bad-subject`, `bad-script` | `compose` | error: `bad-subject` when the front matter does not say what the video covers (MF-DEC-012) |
| `bad-input`, `missing-tool`, `environment`, `narrate-failed` | `narrate` | error |
| `unpinned-model` | `narrate` | warning: `voice.model_revision` is `main`, so a new upload of the model could change the voice |
| `cached` | `narrate`, `render`, `build` | info: the inputs did not change, so the result was kept (`--force` makes it again) |
| `retake`, `check-failed` | `narrate` | warning: scenes still above `quality.max_wer`, or the check wrote no report |
| `missing-tool`, `missing-input`, `podcast-failed` | `podcast` | error |
| `bad-input`, `missing-tool`, `install-failed`, `render-failed` and the `compose` codes | `render` | error |
| `stale-lock` | `render` | info: a HyperFrames lock left by a killed render was removed |
| `no-voice`, `no-consent` | `doctor` | warning: the voice profile is incomplete (a machine can still render) |
| `no-tools` | `doctor` | error: no `tools/` folder (run from a checkout or set `MEDIAFORGE_TOOLS`) |
| the `narrate` and `render` codes | `build` | as in those commands |
| `missing-file`, `checksum`, `stale`, `wer`, `size`, `duration`, `loudness`, `order`, `no-disclosure`, `unreadable`, `bad-input` | `validate` | error: the video cannot be published as it is |
| `no-mp3`, `no-commit`, `no-word-times` | `validate` | warning: no podcast episode, no script commit in the manifest, captions on estimated times |
| `not-valid`, `no-repository`, `no-release`, `upload-failed` | `publish` | error: nothing (or not that book) was published |
| `dry-run`, `feed-incomplete` | `publish` | warning: `--yes` not given; `publish.author`, `publish.owner_email` or a cover missing for the feed |
| `published` | `publish` | info: the files are on the release; commit `media.lock.json` and the feed |
| `not-published`, `missing`, `not-the-published-file`, `wrong-channel`, `bad-privacy`, `youtube-failed` | `youtube` | error: that video was not uploaded |
| `dry-run`, `captions-failed`, `thumbnail-failed`, `playlist-failed` | `youtube` | warning: `--yes` not given; the video is up but that part must be added in YouTube Studio |
| `quota`, `upload-limit` | `youtube` | error: the day's API quota, or the channel's daily upload limit, is spent; run again tomorrow |
| `uploaded`, `already-on-youtube`, `limit`, `nothing-to-upload` | `youtube` | info: the video's address is in `media.lock.json` (commit it) |
| `no-episodes`, `no-feed`, `feed-no-*`, `feed-not-*`, `episode-*`, `cover-not-*`, `cover-format`, `audio-not-online` | `feed` | error: Spotify or Apple Podcasts would refuse the feed |
| `feed-no-category`, `feed-no-language`, `episode-no-length`, `feed-not-pushed`, `cover-size`, `cover-colour`, `audio-no-ranges` | `feed` | warning |
| `feed-ready` | `feed` | info: the address to register once in Spotify for Creators |
| `version-invalid`, `version-mismatch`, `version-file-missing`, `changelog-missing`, `changelog-section-missing`, `tag-exists` | `release` | error, from CoreForge |

## Doctor requirements

Required: `git`, `uv` (narration environments), `ffmpeg` (loudness, poster, MP3), `node` 22.19 or
newer and `npm` (HyperFrames), and the `coreforge` package. Optional: `nvidia-smi`, since an NVIDIA
GPU makes narration fast (MF-DEC-004). The voice profile (`voice.reference`, `voice.consent`) is
checked as a warning, because a machine can render without narrating.
