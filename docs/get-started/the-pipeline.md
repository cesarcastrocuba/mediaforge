# The pipeline

A video goes through six steps. Each one is a command, and `build` runs the first ones in a row.

| Step | Command | What happens |
| --- | --- | --- |
| 1. Script | (in the source repository) | An agent drafts `video/<folder>/script.md` from the content; the author approves it in a pull request (`MF-DEC-006`) |
| 2. Narration | `narrate` | The approved spoken text is narrated with the voice profile, scene by scene; Whisper checks each scene and a scene above `quality.max_wer` is narrated again, up to `quality.attempts` times |
| 3. Figures | (in `render`) | A `figure` scene draws the chapter's Graphviz figure with DiagramForge and reveals its parts as the narration names them (`MF-DEC-014`) |
| 4. Composition and render | `compose`, `render` | The scenes become one HyperFrames page timed by the narration, rendered to `video.mp4` with `poster.jpg`, `captions.vtt` and `manifest.json` |
| 5. Validation | `validate` | Sums, freshness, word error rate, duration, loudness, picture size, order of scenes and captions, and the AI-voice note |
| 6. Publication | `publish --yes` | The files go to the source repository's release; `media.lock.json` and the podcast feed are written there |

`podcast` exports the narration as the episode's MP3; `build` narrates (with the MP3) and renders in
one go.

## Nothing is made twice

A narration or a video is made again only when what it depends on changed. `narration.key` and
`video.key` next to each output hold a SHA-256 of its inputs: the script, the reference recording,
the voice and quality settings and the tool code for a narration; the script, the descriptor, the
narration, the `[output]` settings, the composer and the HyperFrames lock for a video, plus the
chapter, its figures and the DiagramForge version for a chapter video. [Commands](../reference/commands.qmd)
lists them in full.

## Where things live

| What | Where |
| --- | --- |
| Scripts | In the source repository, `video/<folder>/script.md` |
| Reference recording | On the author's machine, never in a repository (`MF-DEC-005`) |
| Outputs | `<output.folder>/<source>/<video>/` on the machine that builds |
| Published files | The source repository's GitHub release (`MF-DEC-008`) |
| Index and feed | `media.lock.json` and `podcast/<language>.xml` in the source repository |
