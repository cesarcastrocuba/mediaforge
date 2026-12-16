# Render

Turns a narrated script into the book video (`MF-DEC-002`, `MF-DEC-007`): `mediaforge compose`
writes a HyperFrames project (one HTML page of scenes styled from the DesignForge tokens, the
Inter fonts and the narration), then HyperFrames renders it to MP4 with headless Chrome and FFmpeg.

| File | Role |
| --- | --- |
| `smoke.py` | A whole video from a synthetic narration, then `validate`: what CI runs to test the render without voice or GPU |
| `package.json`, `package-lock.json` | HyperFrames pinned to an exact version (Apache 2.0) and its dependencies |

Scenes move with plain CSS animations, which HyperFrames seeks frame by frame; no JavaScript
animation library (and so no GSAP licence) is involved. Among the locked dependencies, the
`@img/sharp-libvips-*` binaries are LGPL-3.0-or-later; they are only installed and run, never
redistributed.

## Run

After `mediaforge narrate`, with Node.js 22.19 or newer and FFmpeg installed, on Windows, Linux or
macOS:

```sh
mediaforge render solutions software enterprise
```

It installs the locked HyperFrames (`npm ci` here), removes browser install locks older than ten
minutes that a killed render left in `~/.cache/hyperframes` (they make later renders hang without
a message), composes the project and renders it with telemetry off. Output per book in
`<output.folder>/<book>/<video>/`, next to the narration: `video.mp4` (size, frame rate, title time and
loudness from `[output]`: by default 1920x1080, 30 fps, H.264 and AAC, -16 LUFS and -1.5 dBTP,
the title showing 1.2 s before the narration), `poster.jpg` (at `output.poster_at`),
`captions.vtt` (on the video's clock) and the HyperFrames `project/` it came from. Nothing here is
committed.

## On-screen text

Each scene of `video/<folder>/script.md` may carry:

- `- screen:` items separated by `|`, each `[*]label[: detail][ @cue]`: `*` highlights the item,
  `detail` is a second, smaller line, and `cue` is the spoken word at which the item appears (by
  default the label's first word).
- `- shape:` for a `diagram` scene: `columns`, `flow` (boxes joined by arrows) or `boxes`.
- `- caption:` a line under the diagram or list.

`title` and `closing` scenes take the title, catalog summary and site from `book.yaml`.
