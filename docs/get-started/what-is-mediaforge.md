# What is MediaForge

MediaForge is the video product of the forges. It turns the content of a Git repository into short
narrated videos and podcast episodes, built reproducibly from that repository with the author's
own cloned voice.

## What it makes

| Output | What it is |
| --- | --- |
| `video.mp4` | 1920 x 1080, 30 fps, H.264 and AAC, loudness-normalised (`MF-DEC-007`) |
| `poster.jpg` | The still a player shows before the video starts |
| `captions.vtt` | Subtitles from the script's own words, timed with faster-whisper |
| `narration.mp3` | The podcast episode of the same narration (`MF-DEC-011`) |
| `manifest.json` | SHA-256 sums of the files, the script's path and its last commit |

`publish` puts them in the source repository's GitHub release and writes `media.lock.json` and a
podcast feed beside the content ([`media.lock.json`](../media-lock.md)).

## Who it is for

The forges' handbooks are the first users: an overview video per book and one short video per
chapter. Any repository can take part with a `mediaforge.yaml` and scripts at
`video/<folder>/script.md` ([Sources](../sources.md), `MF-DEC-015`): a course, a project, a set of
documents.

## What it does not hold

| Here (videos) | In CoreForge | In DesignForge | In DiagramForge | In each source repository |
| --- | --- | --- | --- | --- |
| The pipeline, its CLI and its checks | SDLC baseline, forge contract (`doctor`, `status`, `release`) | Themes, tokens, fonts | Figures revealed step by step (`diagramforge.reveal`) | The content, its scripts, `mediaforge.yaml` or `book.yaml`, `media.lock.json` |

## Tech stack

| Part | What it is |
| --- | --- |
| Language | Python (the version is on [Dependencies and versions](../reference/dependencies.qmd)), managed with uv |
| Voice | Chatterbox Multilingual, cloned from the author's reference recording, with the PerTh watermark (`MF-DEC-010`) |
| Checking speech | faster-whisper word error rate per scene (`quality.max_wer`) |
| Composition and rendering | HyperFrames (HTML and CSS scenes rendered to MP4 by headless Chrome and FFmpeg, `MF-DEC-002`), Node.js |
| Audio and video tools | FFmpeg (loudness, poster, MP3) |
| Figures | DiagramForge with Graphviz (`MF-DEC-014`) |
| Look | DesignForge tokens and fonts |
| Hardware | Windows, macOS or Linux; narration wants an NVIDIA GPU with 8 GB or more (`MF-DEC-004`) |
