# Video script format

A video starts from a script in its source repository (a handbook or any repository with
`mediaforge.yaml`, MF-DEC-015), at `video/<folder>/script.md`: `overview` for the whole source,
the file's stem for a chapter or a topic (such as
`video/ch01-architecture-requirements/script.md`). MediaForge narrates only the spoken text,
shows what each scene's bullets ask for and times both to the narration. The script reader is
`mediaforge.script`; the scenes are drawn by `mediaforge.compose`.

## Front matter

```yaml
---
book: solutions-architecture-handbook
book_commit: 9a1ec2316e6710b53ce898cfd822d776b7aa89d1
subject:
  kind: chapter
  source: manuscript/chapters/ch01-architecture-requirements.qmd
language: en
target_seconds: 88
voice: owner-clone
status: approved
---
```

| Key | Meaning |
| --- | --- |
| `book` | The source's id (the book's id in `book.yaml`, or the repository's name) |
| `book_commit` | The source commit the script was written from |
| `subject.kind` | What the video covers (MF-DEC-012, MF-DEC-015): `overview`, `chapter`, `appendix`, `topic` (one file of any repository, such as a lesson), `case` or `document` |
| `subject.source` | For a chapter, appendix or topic: the Markdown or Quarto file it covers (its heading and figure captions are read from it) |
| `subject.companion` | For a case or document: its slug in `xrefs.lock.json` |
| `language` | The narration language (`en` for now) |
| `target_seconds` | The planned length; `validate` allows `quality.duration_tolerance` (25 %) around it. A chapter video lasts 60 to 90 seconds (MF-DEC-007) |
| `voice` | The voice the script was written for |
| `status` | `draft` or `approved`. Only an approved script is narrated (`narrate --allow-draft` overrides it for a test) |

## Scenes

After the front matter and an optional `#` heading with notes for reviewers, each scene is a
`## N. Title` section, numbered from 1 in order. It holds `- key: value` bullets and then the
spoken text as plain paragraphs. A bullet may continue on the next lines when they are indented.

```markdown
## 2. A testable requirement

- layout: list
- visual: the six parts of a useful requirement, one by one; the measure is highlighted
- source: chapter opening, and 1.3 Quality Attribute Scenarios and Budgets
- screen: Source @source | Stimulus @stimulus | Environment @environment | Artifact @artifact |
  Response @response | *Measure @measure

"The platform must be scalable" cannot be tested. A useful requirement names its source, stimulus,
environment, artifact, response and measure.
```

| Bullet | Meaning |
| --- | --- |
| `layout` | How the scene is drawn: see the table below (default `list`) |
| `visual` | What the scene shows, for the reviewer; not drawn |
| `source` | The passage the scene is based on, for the reviewer; not drawn |
| `caption` | A line of text: under the chapter heading of a `title` scene in a chapter video, under the items of a `statement`, `list` or `diagram` scene; in a `figure` scene it replaces the figure's number and title |
| `screen` | The items on screen, separated by `\|` (see below) |
| `shape` | For a `diagram` scene: `boxes` (default), `columns` or `flow` |
| `figure`, `reveal` | For a `figure` scene: the source's figure and the order its parts appear |
| `card`, `reveal` | For a `card` scene: the source's reference card and the order its parts appear |

| Layout | What it draws |
| --- | --- |
| `title` | The series, the source's title and its summary; in a chapter or topic video, the source's title, the file's heading and the `caption` |
| `statement` | A row of large words |
| `list` | Cards, one per item |
| `diagram` | The items as boxes, columns or a left-to-right flow with arrows (`shape`) |
| `figure` | One of the source's own Graphviz figures, revealed part by part |
| `card` | One of the source's reference cards, revealed part by part |
| `closing` | The source's title and address, the items as tags and the AI-voice note |

### Items

An item is `label`, `label: detail`, or either with a leading `*` to highlight it, and an optional
cue: ` @word`. The item appears when the narration speaks that word, as Whisper heard it (MF-DEC-007).
Without a cue, the label's first word is the cue; when neither is spoken, the items are spread
over the scene.

Name the first item or figure part within the first 15 spoken words of its scene (about 6 seconds).
Otherwise the screen stays empty while the narration talks: MediaForge then shows that first part
with the scene, `narrate` refuses the script before spending GPU time, and `compose` and `validate`
warn (`late-start`).

### Spoken text

Write it to be heard: short sentences, numbers and abbreviations in words ("ninety-nine point nine
percent", "artificial intelligence"), no Markdown. The captions are the spoken text, cut into
cues of at most two lines of 42 characters and timed word by word. Around 2.5 words a second is
the narrator's pace: a 90-second chapter video holds about 210 words.

## Figure scenes

A video can show its source's own figures (MF-DEC-014). The figure is drawn from the source's
Graphviz file at render time, in its house style with larger text, so it changes when the source
changes and is never copied.

```markdown
## 4. Worked example: always-on checkout

- layout: figure
- visual: Figure 1.3, the chapter's worked example revealed from the request to the evidence
- source: 1.6 Worked Example
- figure: ch01-scenario-budget
- reveal: goal @stakeholder | scn @scenario | b1 b2 b3 @budgets | dec @pending | ev @tested
```

- `figure` is the file's name, without `.dot`, in the figure folder: `assets/diagrams/src/` in a
  handbook, `figures.folder` in `mediaforge.yaml`. The caption under the figure is its number and
  title in the file that `subject.source` names (the image whose file is `<figure>.png` or
  `<figure>.svg`).
- `reveal` lists the steps, separated by `|`. A step names the parts that appear together (node
  names, or `a->b` for an edge) and, after `@`, the spoken word at which they appear. A step
  without a cue is spread over the scene. `diagramforge reveal <file>` lists a figure's parts.
- An edge appears with the later of its two ends, a cluster with its first node, and a node the
  plan leaves out is there from the start. An unknown part or figure fails `compose`, which lists
  the names the figure has.

How the parts come in is a setting, `output.figure_effects`:

| `figure_effects` | Entrance |
| --- | --- |
| `true` (default) | A node pops in with a small overshoot and glows; an edge draws its line from tail to head, then shows its arrowhead; parts of the same step follow each other by 0.15 s |
| `false` | Each part fades in at its step's time, all parts of a step at once |

Set it in `mediaforge.toml` (`[output]`, `figure_effects = false`) or with
`MEDIAFORGE_OUTPUT_FIGURE_EFFECTS=false`. It is part of the video's cache key, so changing it
renders the video again. Rendering a figure needs Graphviz (`dot`); `mediaforge doctor` says
whether it is installed.

The effects are CSS animations with fixed delays: HyperFrames seeks them frame by frame, so the
same script, narration and settings always give the same video.

## Cards

A video can show a reference card of its source, a one-page view of a chapter, and reveal it part
by part as the narration names each part:

```markdown
- layout: card
- card: ch4
- reveal: main @checklist | panel-info @what | panel-takeaways @authority | sections @sections
```

- `card` names the card: the file `cards.file` (`{name}.svg` by default) in `cards.folder`
  (`cards/` by default), both set in `mediaforge.yaml` ([sources](sources.md)). A handbook's cards
  are `_site/handbook-render/cards/web/<name>-landscape-light.svg`, with `ch1`, `ch2`... as names. The
  card is a DiagramForge card drawn with its parts (`render_card_svg(card, id_prefix=...,
  parts=True)`): each part is a `<g data-part="...">` group. Its fonts are the video's own, so only
  the SVG is read.
- A card is often drawn when the source is built, not kept in its repository. Put the built or
  published site where `cards.folder` points: for a handbook, unpack `book-html.zip` from the
  release of the edition the script names into the book's `_site/` folder, which Git ignores. A
  missing card fails `compose` and says so.
- `reveal` works as in a figure scene. The parts are `header`, `main` (the table, comparison,
  checklist or other main block), `panel-<kind>` (`panel-info` is "What it is",
  `panel-takeaways`, `panel-when`, and others by the card), `sections` and `footer`. A part the plan
  leaves out, such as the header, is there from the start. An unknown part, a missing card or a
  card drawn without parts fails `compose`, which lists the parts the card has.
- A card is a dense page, so the camera moves in on each step's parts as they appear, as close as
  the drawing area allows (at most 2.6 times the whole card), and back out to the whole card 2.5
  seconds before the scene ends. A step on screen for less than a second and a half is shown from
  the whole card.
- Every word on the card is the source's own; the narration says what it points at, and only part
  of it.
