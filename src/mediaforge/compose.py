"""Compose a narrated video as a HyperFrames project: one HTML page of scenes, timed by the narration.

Inputs: the book's ``video/<folder>/script.md`` (scenes, layouts, on-screen text), its ``book.yaml``
(title, catalog summary, repository) and the narration folder that ``tools/narrate`` writes
(``narration.wav`` and ``timings.json``). Output: a folder with ``index.html``, the DesignForge
fonts and a copy of the narration, which ``hyperframes render`` turns into the MP4 (``MF-DEC-002``).

Scenes are plain HTML and CSS styled from the DesignForge theme tokens. Every movement is a CSS
animation whose delay counts from the start of its scene (a HyperFrames clip), which HyperFrames
seeks frame by frame; no
JavaScript animation library is used.

On-screen text comes from each scene's ``- screen:`` bullet: items separated by ``|``, each
``[*]label[: detail][ @cue]``. ``*`` highlights the item, ``detail`` is a smaller second line and
``cue`` is the word of the spoken text at which the item appears (by default the label's first
word; if neither is spoken the items are spread over the scene). A ``diagram`` scene draws its items
as columns (``- shape: columns``), a left-to-right flow with arrows (``flow``) or a grid of boxes
(``boxes``, the default); ``- caption:`` adds a line under it.

A ``figure`` scene draws one of the book's own figures and reveals it part by part as the
narration names each part (``- figure:`` and ``- reveal:``, see :mod:`mediaforge.figure`;
DiagramForge draws and stages it). In a chapter video the title scene shows the chapter's heading.
"""

from __future__ import annotations

import html
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from coreforge.result import Result, Severity
from designforge.assets import asset_dir
from designforge.themes import theme_dir

from . import card as cards
from . import figure as figures
from . import script as scriptmd
from . import source as sources
from .config import DISCLOSURE, Brand, Output, Settings

# The defaults of mediaforge.toml [output] (MF-DEC-007, MF-DEC-013).
WIDTH, HEIGHT, FPS = Output.width, Output.height, Output.fps
LEAD = Output.lead  # seconds a scene appears before its first word
INTRO = Output.intro  # seconds of the title on screen before the narration starts
OUTRO = Output.outro  # seconds the closing stays on screen after the last word
ENTER = 0.6  # seconds an element takes to come in
FONTS = ("Inter-Regular.woff2", "Inter-SemiBold.woff2", "Inter-Bold.woff2")
LAYOUTS = ("title", "statement", "list", "diagram", "figure", "card", "closing")
# The first item or figure part appears at most this many seconds into its scene, or the screen stays
# empty while the narration talks about it (the chapter 4 video: Figure 4.4 stayed empty for 16 s).
# At the narrator's pace of about 2.5 words a second, the script names it within the first 15 words.
FIRST_SECONDS = 6.0
WORDS_PER_SECOND = 2.5
SHAPES = ("boxes", "columns", "flow")


@dataclass
class Item:
    label: str
    detail: str = ""
    cue: str = ""
    highlight: bool = False
    at: float = 0.0  # film time at which the item appears


@dataclass
class Book:
    title: str
    summary: str
    site: str
    repository: str = ""  # owner/name on GitHub, when book.yaml names a GitHub repository
    heading: str = ""  # the chapter's heading, in a chapter or appendix video


def parse_items(screen: str) -> list[Item]:
    """``a | *b: detail @cue`` -> items."""
    items = []
    for raw in screen.split("|"):
        text = raw.strip()
        if not text:
            continue
        cue = ""
        if " @" in text:
            text, _, cue = text.rpartition(" @")
        highlight = text.startswith("*")
        text = text.lstrip("*").strip()
        label, _, detail = text.partition(":")
        items.append(Item(label.strip(), detail.strip(), cue.strip(), highlight))
    return items


def read_book(path: Path) -> Book:
    """Title, summary and site of the source whose descriptor is ``path`` (``book.yaml`` or
    ``mediaforge.yaml``, MF-DEC-015)."""
    return book_of(sources.read(path.parent))


def book_of(source: sources.Source) -> Book:
    return Book(source.title, source.summary, source.site, source.repository)


def cue_time(text: str, sentences: list[dict[str, Any]], word: str) -> float | None:
    """Film time at which ``word`` is spoken in a scene, from its sentences' times."""
    if not word:
        return None
    for sentence in sentences:
        found = re.search(r"\b" + re.escape(word), sentence["text"], flags=re.IGNORECASE)
        if found:
            share = found.start() / max(len(sentence["text"]), 1)
            return float(sentence["start"] + (sentence["end"] - sentence["start"]) * share)
    return None


def time_items(items: list[Item], scene: dict[str, Any], text: str) -> None:
    """Give each item the time its cue is spoken; items without a spoken cue are spread evenly."""
    start, end = float(scene["start"]), float(scene["end"])
    previous = start
    for index, item in enumerate(items):
        words = item.cue or (item.label.split() or [""])[0]
        at = cue_time(text, scene["sentences"], words)
        if at is None:
            # No spoken cue: spread evenly, never before the item to its left.
            at = max(start + (end - start) * 0.8 * index / max(len(items), 1), previous)
        # A spoken cue wins on its own, even when it comes before the cue of an item to its left.
        item.at = previous = at
    _first_on_time(items, start, end)


def time_steps(steps: list[figures.Step], scene: dict[str, Any], text: str) -> None:
    """Each step at the time its cue is spoken; steps without a spoken cue are spread evenly over
    the first 80% of the scene, never before the step before them."""
    start, end = float(scene["start"]), float(scene["end"])
    previous = start
    for index, step in enumerate(steps):
        at = cue_time(text, scene["sentences"], step.cue)
        if at is None:
            at = max(start + (end - start) * 0.8 * (index + 1) / (len(steps) + 1), previous)
        step.at = previous = at
    _first_on_time(steps, start, end)


def _first_on_time(parts: list[Any], start: float, end: float) -> None:
    """A scene never stays empty while it is spoken: when the first item or step would come more than
    ``FIRST_SECONDS`` into the scene, it appears with the scene instead (``late_starts`` warns of it)."""
    if parts and parts[0].at > start + FIRST_SECONDS:
        parts[0].at = start


def words_before(text: str, word: str) -> int | None:
    """How many words are spoken before ``word`` first is, in ``text``; None when it is not spoken."""
    found = re.search(r"\b" + re.escape(word), text, flags=re.IGNORECASE) if word else None
    return len(text[: found.start()].split()) if found else None


def late_starts(script: scriptmd.Script) -> list[str]:
    """Scenes whose first item or figure part is spoken more than ``FIRST_SECONDS`` into them.

    The screen would stay empty while the narration talks; ``compose`` shows that part with the
    scene, but the parts after it still come late, so the spoken text should name it early.
    """
    limit = round(FIRST_SECONDS * WORDS_PER_SECOND)
    found = []
    for scene in script.scenes:
        layout = scene.fields.get("layout", "list")
        if layout in ("title", "closing"):
            continue
        if layout in ("figure", "card"):
            steps = figures.parse_reveal(scene.fields.get("reveal", ""))
            cue = steps[0].cue if steps else ""
        else:
            items = parse_items(scene.fields.get("screen", ""))
            cue = (items[0].cue or (items[0].label.split() or [""])[0]) if items else ""
        before = words_before(scene.text, cue)
        if before is not None and before > limit:
            found.append(
                f"scene {scene.number}: its first part appears after {before} spoken words ({cue!r}), "
                f"about {before / WORDS_PER_SECOND:.0f} s of an empty screen; name it within the first "
                f"{limit} words, or cue the first part on an earlier word"
            )
    return found


def chapter_heading(markdown: str) -> str:
    """``# 3. Architecture Decisions {#sec-x}`` -> ``3. Architecture Decisions``."""
    for line in markdown.splitlines():
        if line.startswith("# "):
            return re.sub(r"\s*\{[^}]*\}\s*$", "", line[2:]).strip()
    return ""


STAGGER = 0.15  # seconds between the parts that come in on the same step
DRAW = 0.7  # seconds an edge's line takes to draw from its tail to its head
EASE = "cubic-bezier(.2,.7,.2,1)"
CARD_VIEW = (1600, 740)  # the card scene's drawing area, in design pixels
CARD_ZOOM = 2.6  # the closest the camera comes to a card, in times the whole card
MOVE = 0.9  # seconds the camera takes to move
HOLD = 2.5  # seconds the whole card is on screen at the end of its scene


def _camera(
    card: cards.Card, offsets: dict[int, float], origin: float, length: float, name: str
) -> tuple[str, str, str]:
    """A card scene's camera: the card's ``viewBox`` widened to the drawing area, and a CSS
    animation (its ``@keyframes`` and the ``style`` of the group that holds the card) that moves
    in on each step's parts when they appear and back out to the whole card ``HOLD`` seconds
    before the scene ends. A step that would be on screen for less than a second and a half is
    shown from the whole card. Like the parts' entrances, it runs on the video's clock, paused."""
    width, height = card.size
    aspect = CARD_VIEW[0] / CARD_VIEW[1]
    if width / height < aspect:
        view = (-(height * aspect - width) / 2, 0.0, height * aspect, height)
    else:
        view = (0.0, -(width / aspect - height) / 2, width, width / aspect)
    whole = (0.0, 0.0, 1.0)
    out = max(length - HOLD - MOVE, 0.0)
    stops: list[tuple[float, tuple[float, float, float]]] = [(0.0, whole)]
    for index, step in enumerate(card.steps, start=1):
        at = offsets[index]
        following = offsets.get(index + 1, out)
        if min(following, out) - at < 1.5:
            continue
        stops.append((at, cards.focus(card, step.names, view, CARD_ZOOM)))
    if len(stops) > 1:
        stops.append((out, whole))
    frames: list[str] = []
    previous = whole
    for at, target in stops:
        for moment, where in ((at, previous), (min(at + MOVE, length), target)):
            x, y, scale = where
            percent = 100 * moment / length if length else 0
            frames.append(
                f"{percent:.3f}% {{ transform: translate({x:.2f}px, {y:.2f}px) scale({scale:.4f}); "
                "animation-timing-function: ease-in-out; }"
            )
        previous = target
    keyframes = f"@keyframes {name} {{ {' '.join(frames)} }}"
    box = " ".join(f"{v:.2f}" for v in view)
    style = (
        f"transform-box: view-box; transform-origin: 0 0; "
        f"animation: {name} {length:.3f}s linear {origin:.2f}s both; animation-play-state: paused"
    )
    return box, f"<style>{keyframes}</style>", style


def _staged_svg(
    figure: figures.Figure | cards.Card, offsets: dict[int, float], origin: float = 0.0, effects: bool = True
) -> str:
    """The figure's SVG with every part's entrance at its step's time.

    ``offsets`` are on the scene's clock and ``origin`` is the scene's start in the video: the
    delays written are on the video's clock. HyperFrames seeks CSS animations on HTML elements
    from their clip's start, but animations on SVG elements only through the page's animation list,
    on the video's clock; they are written paused so that their clock starts at zero, not at the
    moment the page loaded (in a browser the figure then stays hidden: the render reveals it).

    Parts that come in on the same step follow each other by ``STAGGER`` seconds, in the figure's
    order. A node pops in (a small overshoot) and glows; an edge draws its line from tail to head
    and its arrowhead appears when the line arrives; a cluster and the parts of step 0 fade in.
    With ``effects`` off (``output.figure_effects = false``) every part simply fades in at its
    step's time, all at once. Every effect is a CSS animation with a fixed delay, so the renderer, which seeks the page's
    animations frame by frame, draws the same video every time.
    """
    seen: dict[int, int] = {}

    def entrance(tag: str, step: int) -> tuple[str, float, str]:
        order = seen.get(step, 0)
        seen[step] = order + 1
        at = origin + offsets.get(step, offsets[0]) + (order * STAGGER if step and effects else 0.0)
        if 'class="node' in tag or 'data-df-kind="node"' in tag:
            kind = "node"
        elif 'class="edge' in tag or 'data-df-kind="edge"' in tag:
            kind = "edge"
        else:
            kind = "other"
        if not step or not effects:
            return f"reveal {ENTER}s {EASE} {at:.2f}s both", at, "other"
        if kind == "node":
            return f"pop {ENTER}s {EASE} {at:.2f}s both, glow 1.6s ease-out {at:.2f}s", at, kind
        if kind == "edge":
            return f"fade 0.01s linear {at:.2f}s both", at, kind
        return f"reveal {ENTER}s {EASE} {at:.2f}s both", at, kind

    def styled(tag: str, style: str) -> str:
        if ' style="' in tag:
            return tag.replace(' style="', f' style="{style}; ', 1)
        end = -2 if tag.endswith("/>") else -1
        return tag[:end].rstrip() + f' style="{style}"' + tag[end:]

    out: list[str] = []
    pos = 0
    opening = re.compile(r'<g\b[^>]*\bdata-df-step="(\d+)"[^>]*>')
    for match in opening.finditer(figure.svg):
        out.append(figure.svg[pos : match.start()])
        step = int(match.group(1))
        motion, at, kind = entrance(match.group(0), step)
        out.append(styled(match.group(0), f"animation: {motion}; animation-play-state: paused"))
        pos = match.end()
        if kind != "edge":
            continue
        # The edge's own shapes, up to its closing tag (a nested group keeps the plain fade-in).
        close = figure.svg.find("</g>", pos)
        body = figure.svg[pos:close]
        if close < 0 or "<g" in body:
            continue
        line = f"stroke-dasharray: 1; animation: draw {DRAW}s ease-in-out {at:.2f}s both; animation-play-state: paused"
        head = f"animation: fade 0.2s linear {at + DRAW - 0.1:.2f}s both; animation-play-state: paused"
        for shape in re.findall(r"<path\b[^>]*?/?>", body):
            body = body.replace(shape, styled(shape.replace("<path", '<path pathLength="1"', 1), line), 1)
        for shape in re.findall(r"<polygon\b[^>]*?/?>", body):
            body = body.replace(shape, styled(shape, head), 1)
        out.append(body)
        pos = close
    out.append(figure.svg[pos:])
    return "".join(out)


def _tokens() -> dict[str, str]:
    tokens = json.loads((theme_dir() / "tokens.json").read_text(encoding="utf-8"))
    return {name: value["light"] for name, value in tokens["color"].items()}


def _enter(at: float, kind: str = "rise") -> str:
    return f'style="animation: {kind} {ENTER}s cubic-bezier(.2,.7,.2,1) {at:.2f}s both"'


def _item_html(item: Item, kind: str, extra: str = "") -> str:
    classes = f"item {kind}{' hl' if item.highlight else ''}{extra}"
    detail = f'<div class="detail">{html.escape(item.detail)}</div>' if item.detail else ""
    return f'<div class="{classes}" {_enter(item.at)}><div class="label">{html.escape(item.label)}</div>{detail}</div>'


def scene_html(
    scene: scriptmd.Scene,
    timing: dict[str, Any],
    book: Book,
    start: float,
    end: float,
    lead: float = LEAD,
    brand: Brand | None = None,
    disclosure: str = DISCLOSURE,
    figure: figures.Figure | cards.Card | None = None,
    effects: bool = True,
) -> str:
    brand = brand or Brand()
    layout = scene.fields.get("layout", "list")
    if layout not in LAYOUTS:
        raise ValueError(f"scene {scene.number}: unknown layout {layout!r}; use one of {', '.join(LAYOUTS)}")
    items = parse_items(scene.fields.get("screen", ""))
    time_items(items, timing, scene.text)
    # HyperFrames runs a clip's CSS animations on the clip's own clock, which starts at ``start``.
    for item in items:
        item.at = max(item.at - start, lead)
    first = lead
    body: list[str] = []
    if layout == "title" and book.heading:
        # A chapter video: the book above, the chapter's heading, the scene's caption if any.
        body += [
            f'<div class="kicker" {_enter(first)}>{html.escape(book.title)}</div>',
            f"<h1 {_enter(first + 0.15)}>{html.escape(book.heading)}</h1>",
            f'<div class="rule" {_enter(first + 0.35, "grow")}></div>',
        ]
        caption = scene.fields.get("caption", "")
        if caption:
            body.append(f'<p class="summary" {_enter(first + 0.5)}>{html.escape(caption)}</p>')
    elif layout == "title":
        if brand.series:
            body.append(f'<div class="kicker" {_enter(first)}>{html.escape(brand.series)}</div>')
        body += [
            f"<h1 {_enter(first + 0.15)}>{html.escape(book.title)}</h1>",
            f'<div class="rule" {_enter(first + 0.35, "grow")}></div>',
            f'<p class="summary" {_enter(first + 0.5)}>{html.escape(book.summary)}</p>',
        ]
    elif layout == "closing":
        body += [
            f"<h1 {_enter(first)}>{html.escape(book.title)}</h1>",
            f'<p class="url" {_enter(first + 0.3)}>{html.escape(book.site)}</p>',
            f'<div class="row companions">{"".join(_item_html(i, "tag") for i in items)}</div>',
            f'<p class="note" {_enter(first + 0.6)}>{html.escape(disclosure)}</p>',
        ]
    else:
        body.append(f'<div class="kicker" {_enter(first)}>{scene.number:02d} · {html.escape(scene.title)}</div>')
        if layout == "statement":
            body.append(f'<div class="row statement">{"".join(_item_html(i, "word") for i in items)}</div>')
        elif layout == "figure":
            if not isinstance(figure, figures.Figure):
                raise ValueError(f"scene {scene.number}: a figure scene needs - figure: and - reveal:")
            time_steps(figure.steps, timing, scene.text)
            offsets = {0: first + 0.2}
            for index, step in enumerate(figure.steps, start=1):
                offsets[index] = max(step.at - start, first + 0.4)
            body.append(
                f'<div class="artwork" {_enter(first + 0.2, "fade")}>{_staged_svg(figure, offsets, start, effects)}</div>'
            )
            label = f"Figure {figure.number} · {figure.title}" if figure.number else figure.title
            caption = scene.fields.get("caption", "") or label
            if caption:
                body.append(f'<p class="caption" {_enter(first + 0.4)}>{html.escape(caption)}</p>')
        elif layout == "card":
            if not isinstance(figure, cards.Card):
                raise ValueError(f"scene {scene.number}: a card scene needs - card: and - reveal:")
            time_steps(figure.steps, timing, scene.text)
            offsets = {0: first + 0.2}
            for index, step in enumerate(figure.steps, start=1):
                offsets[index] = max(step.at - start, first + 0.4)
            svg = _staged_svg(figure, offsets, start, effects)
            if figure.size[0] and figure.size[1]:
                box, keyframes, style = _camera(figure, offsets, start, end - start, f"camera-{scene.number:02d}")
                svg = re.sub(r'viewBox="[^"]*"', f'viewBox="{box}"', svg, count=1)
                svg = re.sub(r"(<svg\b[^>]*>)", rf'\1<g class="camera" style="{style}">', svg, count=1)
                svg = svg[: svg.rindex("</svg>")] + "</g></svg>"
                body.append(keyframes)
            body.append(f'<div class="artwork refcard" {_enter(first + 0.2, "fade")}>{svg}</div>')
        elif layout == "list":
            short = all(not i.detail and len(i.label) <= 28 for i in items)
            kind = "tag" if short else "card"
            body.append(
                f'<div class="{"row" if short else "grid"} list">{"".join(_item_html(i, kind) for i in items)}</div>'
            )
        else:
            shape = scene.fields.get("shape", "boxes")
            if shape not in SHAPES:
                raise ValueError(f"scene {scene.number}: unknown shape {shape!r}; use one of {', '.join(SHAPES)}")
            parts = []
            for index, item in enumerate(items):
                if shape == "flow" and index:
                    parts.append(f'<div class="arrow" {_enter(item.at, "fade")}>→</div>')
                parts.append(_item_html(item, "box", f" {shape}"))
            columns = f' style="grid-template-columns: repeat({min(len(items), 4)}, 1fr)"' if shape == "boxes" else ""
            body.append(f'<div class="diagram {shape}"{columns}>{"".join(parts)}</div>')
        caption = scene.fields.get("caption", "") if layout not in ("figure", "card") else ""
        if caption:
            last = max([i.at for i in items] + [first]) + 0.3
            body.append(f'<p class="caption" {_enter(last)}>{html.escape(caption)}</p>')
    return (
        f'<section id="scene-{scene.number:02d}" class="clip scene {"refcard" if layout == "card" else layout}" data-start="{start:.3f}" '
        f'data-duration="{end - start:.3f}" data-track-index="0">{"".join(body)}</section>'
    )


DESIGN_WIDTH = 1920  # the scenes are laid out at this width and zoomed to output.width


def stylesheet(color: dict[str, str], width: int = WIDTH, height: int = HEIGHT) -> str:
    scale = width / DESIGN_WIDTH
    return f"""
@font-face {{ font-family: Inter; src: url(fonts/Inter-Regular.woff2) format("woff2"); font-weight: 400; }}
@font-face {{ font-family: Inter; src: url(fonts/Inter-SemiBold.woff2) format("woff2"); font-weight: 600; }}
@font-face {{ font-family: Inter; src: url(fonts/Inter-Bold.woff2) format("woff2"); font-weight: 700; }}
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
html, body {{ width: {width}px; height: {height}px; overflow: hidden; background: {color["canvas"]}; }}
#root {{ position: relative; width: {width}px; height: {height}px; font-family: Inter, sans-serif;
  color: {color["text"]}; background: {color["canvas"]}; }}
#root::before {{ content: ""; position: absolute; inset: 0 0 auto 0; height: {14 * scale:.2f}px; background: {color["accent_solid"]}; }}
#root > * {{ zoom: {scale:.6f}; }}
.footer {{ position: absolute; left: 160px; right: 160px; bottom: 56px; display: flex; justify-content: space-between;
  font-size: 24px; color: {color["muted"]}; border-top: 2px solid {color["border"]}; padding-top: 18px; }}
.scene {{ position: absolute; left: 160px; top: 120px; width: 1600px; height: 780px; display: flex;
  flex-direction: column; justify-content: center; gap: 40px; }}
.kicker {{ font-size: 30px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: {color["accent"]}; }}
h1 {{ font-size: 112px; font-weight: 700; line-height: 1.04; letter-spacing: -.025em; color: {color["heading"]}; }}
.rule {{ width: 240px; height: 10px; border-radius: 5px; background: {color["accent_solid"]}; transform-origin: left; }}
.summary {{ font-size: 42px; line-height: 1.38; color: {color["muted"]}; max-width: 1420px; }}
.url {{ font-size: 46px; font-weight: 600; color: {color["accent"]}; }}
.note {{ font-size: 26px; color: {color["muted"]}; }}
.caption {{ font-size: 34px; color: {color["muted"]}; }}
.row {{ display: flex; flex-wrap: wrap; gap: 24px 28px; align-items: center; }}
.grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 24px; }}
.item {{ border-radius: 16px; }}
.label {{ font-weight: 700; }}
.detail {{ margin-top: 10px; font-size: 28px; line-height: 1.35; font-weight: 400; color: {color["muted"]}; }}
.word {{ font-size: 84px; font-weight: 700; color: {color["heading"]}; padding-right: 36px; }}
.tag {{ font-size: 40px; padding: 18px 34px; background: {color["surface"]}; border: 2px solid {color["border"]}; border-radius: 999px; }}
.card {{ font-size: 38px; padding: 30px 36px; background: {color["surface"]}; border: 2px solid {color["border"]};
  border-left: 10px solid {color["accent_solid"]}; }}
.diagram {{ display: flex; gap: 28px; align-items: stretch; }}
.diagram.boxes {{ display: grid; gap: 28px; }}
.diagram.flow {{ align-items: center; }}
.box {{ flex: 1; font-size: 38px; padding: 36px 34px; background: {color["surface"]}; border: 2px solid {color["border"]}; }}
.box.columns {{ min-height: 360px; }}
.box.columns .label {{ font-size: 44px; }}
.box.columns .detail {{ font-size: 32px; }}
.box.boxes {{ min-height: 180px; }}
.artwork {{ flex: 1; min-height: 0; display: flex; justify-content: center; }}
.artwork svg {{ width: 100%; height: 100%; overflow: visible; }}
.artwork svg g.graph > polygon {{ fill: transparent; stroke: none; }}
.artwork svg text {{ font-family: "Liberation Sans", Arial, Helvetica, sans-serif; }}
.artwork svg g[data-df-step] {{ transform-box: fill-box; transform-origin: center; }}
.scene.figure {{ top: 96px; height: 820px; justify-content: flex-start; gap: 24px; }}
.scene.refcard {{ top: 96px; height: 820px; justify-content: flex-start; gap: 24px; }}
.artwork.refcard {{ flex: none; width: {CARD_VIEW[0]}px; height: {CARD_VIEW[1]}px; }}
.artwork.refcard svg {{ overflow: hidden; }}
.artwork.refcard svg text {{ font-family: Inter, "Liberation Sans", Arial, Helvetica, sans-serif; }}
.arrow {{ font-size: 64px; font-weight: 700; color: {color["accent"]}; }}
.hl {{ background: {color["accent_solid"]}; border-color: {color["accent_solid"]}; color: {color["on_solid"]}; }}
.hl .detail {{ color: {color["on_solid"]}; opacity: .9; }}
.word.hl {{ background: none; color: {color["accent"]}; }}
@keyframes rise {{ from {{ opacity: 0; transform: translateY(28px); }} to {{ opacity: 1; transform: none; }} }}
@keyframes fade {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
@keyframes reveal {{ from {{ opacity: 0; transform: scale(.94); }} to {{ opacity: 1; transform: none; }} }}
@keyframes pop {{ 0% {{ opacity: 0; transform: scale(.6); }} 60% {{ opacity: 1; transform: scale(1.06); }}
  100% {{ opacity: 1; transform: none; }} }}
@keyframes draw {{ from {{ stroke-dashoffset: 1; }} to {{ stroke-dashoffset: 0; }} }}
@keyframes glow {{ 0% {{ filter: none; }} 30% {{ filter: drop-shadow(0 0 4px {color["accent_solid"]}); }}
  100% {{ filter: none; }} }}
@keyframes grow {{ from {{ opacity: 0; transform: scaleX(0); }} to {{ opacity: 1; transform: none; }} }}
"""


def shift(timings: dict[str, Any], offset: float) -> dict[str, Any]:
    """The narration timings moved ``offset`` seconds later on the film's clock."""
    scenes = []
    for scene in timings["scenes"]:
        sentences = [
            {**sentence, "start": sentence["start"] + offset, "end": sentence["end"] + offset}
            for sentence in scene["sentences"]
        ]
        moved = {**scene, "start": scene["start"] + offset, "end": scene["end"] + offset, "sentences": sentences}
        if "words" in scene:
            moved["words"] = [{**w, "start": w["start"] + offset, "end": w["end"] + offset} for w in scene["words"]]
        scenes.append(moved)
    return {**timings, "scenes": scenes}


def captions(timings: dict[str, Any]) -> str:
    """Cued on the heard words when the check timed them (MF-DEC-007), else on sentence times."""
    scenes = timings["scenes"]
    if all("words" in scene for scene in scenes):
        texts = [s["text"] for scene in scenes for s in scene["sentences"]]
        words = [(w["text"], float(w["start"]), float(w["end"])) for scene in scenes for w in scene["words"]]
        return scriptmd.webvtt_words(texts, words)
    return scriptmd.webvtt([(s["start"], s["end"], s["text"]) for scene in scenes for s in scene["sentences"]])


def compose(
    script_path: Path, repo: Path, narration: Path, out: Path, settings: Settings | None = None
) -> dict[str, Any]:
    """Write the HyperFrames project to ``out`` and return a summary (scenes, seconds)."""
    script = scriptmd.parse(script_path.read_text(encoding="utf-8"))
    spoken = json.loads((narration / "timings.json").read_text(encoding="utf-8"))
    settings = settings or Settings()
    output = settings.output
    timings = shift(spoken, output.intro)
    by_number = {scene["scene"]: scene for scene in timings["scenes"]}
    missing = [scene.number for scene in script.scenes if scene.number not in by_number]
    if missing:
        raise ValueError(f"timings.json has no times for scenes {missing}: narrate the script again")
    source = sources.read(repo)
    book = book_of(source)
    chapter = repo / script.meta["subject.source"] if script.meta.get("subject.source") else None
    if chapter and chapter.is_file():
        book.heading = chapter_heading(chapter.read_text(encoding="utf-8"))
    drawn: dict[int, figures.Figure | cards.Card] = {}
    for scene in script.scenes:
        if scene.fields.get("layout") == "card":
            name = scene.fields.get("card", "")
            if not name:
                raise ValueError(f"scene {scene.number}: a card scene needs - card: <name in {source.cards_folder}>")
            drawn[scene.number] = cards.load(source, name, scene.fields.get("reveal", ""), f"s{scene.number:02d}-")
        if scene.fields.get("layout") == "figure":
            name = scene.fields.get("figure", "")
            if not name:
                raise ValueError(
                    f"scene {scene.number}: a figure scene needs - figure: <name in {source.figures_folder}>"
                )
            prefix = f"s{scene.number:02d}-"
            drawn[scene.number] = figures.load(source, name, scene.fields.get("reveal", ""), prefix, chapter)
    total = round(output.intro + float(spoken["seconds"]) + output.outro, 3)

    sections = []
    for index, scene in enumerate(script.scenes):
        timing = by_number[scene.number]
        start = 0.0 if index == 0 else max(float(timing["start"]) - output.lead, 0.0)
        following = script.scenes[index + 1].number if index + 1 < len(script.scenes) else None
        end = total if following is None else max(float(by_number[following]["start"]) - output.lead, start + 0.5)
        sections.append(
            scene_html(
                scene,
                timing,
                book,
                start,
                end,
                output.lead,
                settings.brand,
                settings.publish.disclosure,
                drawn.get(scene.number),
                output.figure_effects,
            )
        )

    out.mkdir(parents=True, exist_ok=True)
    (out / "fonts").mkdir(exist_ok=True)
    for name in FONTS:
        (out / "fonts" / name).write_bytes(asset_dir("fonts/inter").joinpath(name).read_bytes())
    shutil.copyfile(narration / "narration.wav", out / "narration.wav")
    # Captions on the film's clock, so they stay in sync with the delayed narration.
    (out / "captions.vtt").write_text(captions(timings), encoding="utf-8")
    footer = (
        f'<div class="footer clip" data-start="0" data-duration="{total}" data-track-index="1">'
        f"<span>{html.escape(book.title)}</span><span>{html.escape(book.site)}</span></div>"
    )
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width={output.width}, height={output.height}">
<title>{html.escape(book.title)}: {html.escape(script.meta.get("subject.kind", "video"))}</title>
<style>{stylesheet(_tokens(), output.width, output.height)}</style></head>
<body><div id="root" data-composition-id="main" data-no-timeline data-start="0" data-duration="{total}" data-width="{output.width}" data-height="{output.height}">
{chr(10).join(sections)}
{footer}
<audio id="narration" class="clip" src="narration.wav" data-start="{output.intro}" data-duration="{spoken["seconds"]}" data-track-index="2"></audio>
</div></body></html>
"""
    (out / "index.html").write_text(page, encoding="utf-8")
    (out / "package.json").write_text(
        json.dumps({"name": "mediaforge-video", "private": True}) + "\n", encoding="utf-8"
    )
    return {"scenes": len(sections), "seconds": total, "fps": output.fps, "out": str(out)}


def compose_command(book: Path, folder: str, narration: Path, out: Path, settings: Settings | None = None) -> Result:
    """``mediaforge compose``: the HyperFrames project of one book video, as a forge result."""
    result = Result(command="compose", product="mediaforge")
    script_path = book / "video" / folder / "script.md"
    if not sources.is_source(book):
        result.add("missing-input", f"{book} has neither {sources.DESCRIPTOR} nor {sources.BOOK}", file=str(book))
    for path in (script_path, narration / "timings.json", narration / "narration.wav"):
        if not path.is_file():
            result.add("missing-input", f"{path} not found", file=str(path))
    if result.problems:
        return result
    script = scriptmd.parse(script_path.read_text(encoding="utf-8"))
    if script.meta.get("status") != "approved":
        result.add("script-not-approved", f"{script_path} is not approved", file=str(script_path))
        return result
    for problem in scriptmd.subject_problems(script.meta):
        result.add("bad-subject", problem, file=str(script_path))
    if result.problems:
        return result
    for problem in late_starts(script):
        result.add("late-start", problem, Severity.WARNING, file=str(script_path))
    try:
        result.data.update(compose(script_path, book, narration, out, settings))
    except ValueError as exc:
        result.add("bad-script", str(exc), file=str(script_path))
        return result
    result.artifacts.append(str(out / "index.html"))
    return result
