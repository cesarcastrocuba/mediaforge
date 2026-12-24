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

A card is a dense page, so the camera moves in on each step's parts as they appear, close enough
to read them, and back out to the whole card before the scene ends (:func:`camera`).
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

from diagramforge import reveal

from . import figure as figures
from . import source as sources

PART = re.compile(r'<g\b([^>]*)\bdata-part="([^"]+)"([^>]*)>')
SVG = "{http://www.w3.org/2000/svg}"

Box = tuple[float, float, float, float]  # left, top, right, bottom, in the card's units


@dataclass
class Card:
    name: str
    svg: str  # ready to inline: every part carries data-df-step
    steps: list[figures.Step]
    parts: tuple[str, ...]
    size: tuple[float, float] = (0.0, 0.0)  # the card's viewBox width and height
    boxes: dict[str, Box] = field(default_factory=dict)  # where each part is drawn


def parts(svg: str) -> tuple[str, ...]:
    """The parts of a card drawn with ``parts=True``, in drawing order."""
    return tuple(match.group(2) for match in PART.finditer(svg))


def _number(value: str | None) -> float:
    found = re.match(r"\s*(-?[\d.]+)", value or "")
    return float(found.group(1)) if found else 0.0


def boxes(svg: str) -> tuple[tuple[float, float], dict[str, Box]]:
    """The card's size and the box each part is drawn in: the union of its rectangles, icons and
    lines of text (a text's width is estimated from its length and font size)."""
    root = ET.fromstring(svg)
    view = [float(v) for v in (root.get("viewBox") or "0 0 0 0").replace(",", " ").split()]
    size = (view[2], view[3]) if len(view) == 4 else (_number(root.get("width")), _number(root.get("height")))
    found: dict[str, Box] = {}
    for group in root.iter(f"{SVG}g"):
        name = group.get("data-part")
        if not name:
            continue
        spans: list[Box] = []
        for element in group.iter():
            tag = element.tag.removeprefix(SVG)
            if tag in ("rect", "svg", "image"):
                x, y = _number(element.get("x")), _number(element.get("y"))
                spans.append((x, y, x + _number(element.get("width")), y + _number(element.get("height"))))
            elif tag == "text" and element.get("x") is not None and element.get("y") is not None:
                x, y = _number(element.get("x")), _number(element.get("y"))
                height = _number(element.get("font-size")) or 10.0
                width = 0.55 * height * len("".join(element.itertext()))
                anchor = element.get("text-anchor", "start")
                left = x - width if anchor == "end" else x - width / 2 if anchor == "middle" else x
                spans.append((left, y - height, left + width, y + 0.3 * height))
        spans = [b for b in spans if b[2] > b[0] or b[3] > b[1]]
        if spans:
            found[name] = (
                min(b[0] for b in spans),
                min(b[1] for b in spans),
                max(b[2] for b in spans),
                max(b[3] for b in spans),
            )
    return size, found


def focus(card: Card, names: list[str], view: Box, most: float) -> tuple[float, float, float]:
    """The camera that shows the parts ``names`` as large as fits ``view`` (left, top, width,
    height in the card's units), at most ``most`` times the whole card: ``(x, y, scale)``, a
    point ``p`` of the card drawn at ``scale * p + (x, y)``."""
    spans = [card.boxes[n] for n in names if n in card.boxes]
    if not spans:
        return 0.0, 0.0, 1.0
    pad = 12.0
    left, top = min(b[0] for b in spans) - pad, min(b[1] for b in spans) - pad
    right, bottom = max(b[2] for b in spans) + pad, max(b[3] for b in spans) + pad
    vx, vy, vw, vh = view
    scale = max(1.0, min(vw / (right - left), vh / (bottom - top), most))
    cx, cy = (left + right) / 2, (top + bottom) / 2
    return vx + vw / 2 - scale * cx, vy + vh / 2 - scale * cy, scale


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
    size, drawn = boxes(svg)
    return Card(name, reveal.inline(staged, prefix), steps, parts(svg), size, drawn)


def names(fields: list[dict[str, str]]) -> list[str]:
    """The cards that a script's scenes (their bullets) show."""
    return [f["card"] for f in fields if f.get("layout") == "card" and f.get("card")]
