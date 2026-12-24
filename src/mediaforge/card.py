"""A reference card in a video, revealed part by part as the narration names each part.

A ``card`` scene names one of the source's reference cards and a reveal plan::

    - layout: card
    - card: ch4
    - reveal: main @checklist | panel-info @what | panel-takeaways @authority | sections @sections

``card`` is the card's name in the source's card folder (``cards.folder`` in ``mediaforge.yaml``,
:data:`CARDS` by default), without ``.svg``. The card is a DiagramForge card drawn with its parts
(``render_card_svg(card, id_prefix=..., parts=True)``, DiagramForge 0.9.0): every part is a
``<g data-part="...">`` group, such as ``header``, ``main``, ``panel-info`` (What it is),
``panel-takeaways``, ``panel-when``, ``sections`` and ``footer``. ``reveal`` lists the steps,
separated by ``|``: the parts that appear and, after ``@``, the spoken word at which they appear,
as in a ``figure`` scene. A part the plan leaves out, such as the header, is there from the start.
MediaForge only decides when each part shows; the card's words are the source's own.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from diagramforge import reveal

from . import figure as figures
from . import source as sources

PART = re.compile(r'<g\b([^>]*)\bdata-part="([^"]+)"([^>]*)>')


@dataclass
class Card:
    name: str
    svg: str  # ready to inline: every part carries data-df-step
    steps: list[figures.Step]
    parts: tuple[str, ...]


def parts(svg: str) -> tuple[str, ...]:
    """The parts of a card drawn with ``parts=True``, in drawing order."""
    return tuple(match.group(2) for match in PART.finditer(svg))


def stage(svg: str, plan: list[figures.Step]) -> str:
    """``svg`` with ``data-df-step`` on every part's group: its step in ``plan``, or 0 if left out."""
    found = parts(svg)
    if not found:
        raise ValueError("the card has no parts: draw it with DiagramForge's parts=True")
    steps: dict[str, int] = {}
    for index, step in enumerate(plan, start=1):
        for name in step.names:
            if name not in found:
                raise ValueError(f"no part {name!r}; the card has {', '.join(found)}")
            if name in steps:
                raise ValueError(f"part {name!r} is in two steps")
            steps[name] = index
    return PART.sub(
        lambda m: f'<g{m.group(1)}data-part="{m.group(2)}"{m.group(3)} data-df-step="{steps.get(m.group(2), 0)}">',
        svg,
    )


def load(origin: sources.Source, name: str, plan: str, prefix: str) -> Card:
    """The card ``name`` of a source repository, staged by ``plan`` (a ``reveal`` bullet)."""
    path = origin.card(name)
    if not path.is_file():
        raise ValueError(
            f"card {name!r}: {path} not found. Cards are drawn when the source is built: build it, or"
            " unpack its published site (for a handbook, book-html.zip of its release) into the source folder"
        )
    steps = figures.parse_reveal(plan)
    if not steps:
        raise ValueError(f"card {name!r} needs a reveal: bullet with at least one step")
    svg = path.read_text(encoding="utf-8")
    try:
        staged = stage(svg, steps)
    except ValueError as error:
        raise ValueError(f"card {name!r}: {error}") from error
    return Card(name, reveal.inline(staged, prefix), steps, parts(svg))


def names(fields: list[dict[str, str]]) -> list[str]:
    """The cards that a script's scenes (their bullets) show."""
    return [f["card"] for f in fields if f.get("layout") == "card" and f.get("card")]
