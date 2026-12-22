# Chapter videos

A chapter video explains one chapter in 60 to 90 seconds and shows the chapter's own figures,
revealing each one part by part as the narration names its parts (`MF-DEC-014`).

## The script

The script lives at `video/<chapter file stem>/script.md` with `subject.kind: chapter` (or
`appendix`, or `topic` for one file of any repository) and `subject.source` naming the file it
covers ([Script format](../script-format.md)). A `figure` scene names the figure's Graphviz source
and a reveal plan:

```markdown
## 4. Worked example: always-on checkout

- layout: figure
- figure: ch01-scenario-budget
- reveal: goal @stakeholder | scn @scenario | b1 b2 b3 @budgets | dec @pending | ev @tested
```

## How a figure is revealed

DiagramForge draws the figure from the source repository in its house style, with larger text and
tighter spacing for the screen, and decides which part belongs to which step
(`diagramforge.reveal`). MediaForge only times each step on the spoken word after `@`. The figure
is drawn from the source at render time, never copied, and its caption is the number and title the
chapter gives it. The machine that renders needs Graphviz; `output.figure_effects` chooses between
nodes that pop in and edges that draw (the default), or parts that fade in.

## Build it

```bash
uv run mediaforge build solutions --video ch01-architecture-requirements
uv run mediaforge validate solutions --video ch01-architecture-requirements
```

## Where it stands

Solutions Architecture chapter 1: script approved in the book, video built and validated on the
Owner's PC (91.4 s), approved by the Owner, not yet published. The next chapters wait for the
Owner's go-ahead ([Status](../project/status.qmd)).
