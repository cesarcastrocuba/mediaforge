"""A book's figure in a video, revealed part by part as the narration names each part.

A ``figure`` scene names one of the book's Graphviz figures and a reveal plan::

    - layout: figure
    - figure: ch03-add-loop
    - reveal: d n1 @driver | s @solution | i n2 @instantiate | v @verify | adr @record

``figure`` is the source's name in ``assets/diagrams/src/`` (without ``.dot``). ``reveal`` lists
the steps, separated by ``|``: the parts that appear (node names, ``a->b`` for an edge, as
``diagramforge reveal <file>`` lists them) and, after ``@``, the spoken word at which they appear
(without a cue the steps are spread over the scene). DiagramForge draws the figure in the book's
own house style (with larger text, :data:`ON_SCREEN`) and decides which part belongs to which step (``diagramforge.reveal``): an edge
comes with the later of its ends, a cluster with its first node, and a node the plan leaves out is
there from the start. MediaForge only decides when each step shows. The figure is never copied:
it is drawn from the book's source at render time, so it changes when the book changes.

The figure's number and title come from the chapter that ``subject.source`` names, from the image
whose path ends in ``rendered/<figure>.png``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from diagramforge import graphviz, reveal

SOURCES = Path("assets") / "diagrams" / "src"
# A figure on a screen is read from afar and only for a few seconds: the book's house style with
# larger text and tighter spacing, so the text takes a larger share of the drawing.
ON_SCREEN = {"fontsize": 16, "ranksep": 0.3, "nodesep": 0.25}


@dataclass
class Step:
    names: list[str]
    cue: str = ""
    at: float = 0.0  # film time at which the step appears


@dataclass
class Figure:
    name: str
    svg: str  # staged and ready to inline: every part carries data-df-step
    steps: list[Step]
    number: str = ""  # "3.3", from the chapter
    title: str = ""  # "The Attribute-Driven Design iteration"


def parse_reveal(text: str) -> list[Step]:
    """``a b @cue | c`` -> steps."""
    steps = []
    for raw in text.split("|"):
        part = raw.strip()
        if not part:
            continue
        cue = ""
        if "@" in part:
            part, _, cue = part.partition("@")
        names = part.split()
        if not names:
            raise ValueError(f"reveal step {raw.strip()!r} names no part")
        steps.append(Step(names, cue.strip()))
    return steps


def source(repo: Path, name: str) -> Path:
    return repo / SOURCES / f"{name}.dot"


def caption(chapter: str, name: str) -> tuple[str, str]:
    """The number and title of the figure drawn from ``name`` in a chapter's Markdown."""
    image = re.compile(r"!\[(?:Figure\s+([\w.]+)\s*[—–-]+\s*)?([^\]]*)\]\([^)]*rendered/" + re.escape(name) + r"\.png")
    found = image.search(chapter)
    return (found.group(1) or "", found.group(2).strip()) if found else ("", "")


def load(repo: Path, name: str, plan: str, prefix: str, chapter: Path | None = None) -> Figure:
    """The figure ``name`` of the book at ``repo``, staged by ``plan`` (a ``reveal`` bullet)."""
    path = source(repo, name)
    if not path.is_file():
        raise ValueError(f"figure {name!r}: {path} not found")
    steps = parse_reveal(plan)
    if not steps:
        raise ValueError(f"figure {name!r} needs a reveal: bullet with at least one step")
    try:
        book = graphviz.Book(repo)
        drawn = graphviz.svg(path.read_text(encoding="utf-8"), {**graphviz.STYLES[book.style_name()], **ON_SCREEN})
        staged = reveal.stage(drawn, [step.names for step in steps])
    except reveal.RevealError as error:
        raise ValueError(f"figure {name!r}: {error}") from error
    except RuntimeError as error:  # Graphviz missing or failing
        raise ValueError(f"figure {name!r}: {error}") from error
    number, title = caption(chapter.read_text(encoding="utf-8"), name) if chapter and chapter.is_file() else ("", "")
    return Figure(name, reveal.inline(staged.svg, prefix), steps, number, title)


def names(fields: list[dict[str, str]]) -> list[str]:
    """The figures that a script's scenes (their bullets) draw."""
    return [f["figure"] for f in fields if f.get("layout") == "figure" and f.get("figure")]
