# Overview videos

An overview video presents a whole source in about two minutes: for a handbook, what the book is
for, who it is for and how it is organised (`MF-DEC-007`, `MF-DEC-012`).

## The script

The script lives at `video/overview/script.md` with `subject.kind: overview`
([Script format](../script-format.md)). The title and closing scenes take the source's `title`,
`summary` and `site` from `mediaforge.yaml` or `book.yaml`; `brand.series`, when set, is the line
above the title.

## Build it

```bash
uv run mediaforge build solutions          # overview is the default video
uv run mediaforge validate solutions
```

## Where it stands

The three architecture handbooks (Solutions, Software and Enterprise Architecture) have approved
overview scripts; their videos were built and passed `validate` on the Owner's PC and are not yet
published ([Status](../project/status.qmd)). Their scripts are on [Scripts](../examples/scripts.md).
