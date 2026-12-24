"""Chapter videos: a reference card revealed part by part as the narration names each part."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from mediaforge import card as cards
from mediaforge import cli
from mediaforge import figure as figures
from mediaforge import source as sources
from mediaforge.compose import late_starts
from mediaforge.script import parse

# A card as DiagramForge draws it with parts=True (render_card_svg(card, id_prefix="ch4", parts=True)).
CARD = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 760" width="1200" height="760">'
    '<g id="ch4-header" data-part="header"><text>Architecture Governance</text></g>'
    '<g id="ch4-main" data-part="main"><text>Review checklist</text></g>'
    '<g id="ch4-panel-info" data-part="panel-info"><text>What it is</text></g>'
    '<g id="ch4-panel-takeaways" data-part="panel-takeaways"><text>Key takeaways</text></g>'
    '<g id="ch4-sections" data-part="sections"><text>Sections</text></g>'
    "</svg>"
)

SCRIPT = """---
book: example-handbook
subject:
  kind: chapter
  source: manuscript/chapters/ch04-governance.qmd
status: approved
---

## 1. Title

- layout: title

A first sentence.

## 2. The chapter at a glance

- layout: card
- card: ch4
- reveal: main @checklist | panel-info @what | panel-takeaways @authority | sections @sections

At its center, the review checklist. What it is: a feedback system. The key idea: authority follows
scope. Eleven sections cover it.
"""

BOOK = """title: "Example Handbook"
repository:
  url: "https://github.com/someone/handbook-example"
"""


def test_parts_are_read_in_drawing_order() -> None:
    assert cards.parts(CARD) == ("header", "main", "panel-info", "panel-takeaways", "sections")


def test_stage_puts_each_part_on_its_step_and_the_rest_on_step_zero() -> None:
    staged = cards.stage(CARD, figures.parse_reveal("main @a | panel-info panel-takeaways @b"))
    steps = dict(re.findall(r'data-part="([^"]+)" data-df-step="(\d+)"', staged))
    assert steps == {"header": "0", "main": "1", "panel-info": "2", "panel-takeaways": "2", "sections": "0"}


def test_stage_refuses_unknown_parts_repeated_parts_and_cards_without_parts() -> None:
    with pytest.raises(ValueError, match="no part 'ghost'"):
        cards.stage(CARD, figures.parse_reveal("ghost @a"))
    with pytest.raises(ValueError, match="two steps"):
        cards.stage(CARD, figures.parse_reveal("main @a | main @b"))
    with pytest.raises(ValueError, match="parts=True"):
        cards.stage("<svg><text>flat</text></svg>", figures.parse_reveal("main @a"))


def test_card_names_of_a_script() -> None:
    fields = [{"layout": "title"}, {"layout": "card", "card": "ch4"}, {"layout": "figure", "figure": "x"}]
    assert cards.names(fields) == ["ch4"]


def test_late_starts_checks_the_first_part_of_a_card_scene() -> None:
    late = SCRIPT.replace(
        "At its center, the review checklist.",
        "One two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen, the checklist.",
    )
    assert late_starts(parse(SCRIPT)) == []
    assert "scene 2" in late_starts(parse(late))[0]


def _inputs(tmp_path: Path, script: str = SCRIPT) -> tuple[Path, Path]:
    book = tmp_path / "book"
    (book / "video" / "ch04-governance").mkdir(parents=True)
    (book / "video" / "ch04-governance" / "script.md").write_text(script, encoding="utf-8")
    (book / "book.yaml").write_text(BOOK, encoding="utf-8")
    (book / "manuscript" / "chapters").mkdir(parents=True)
    (book / "manuscript" / "chapters" / "ch04-governance.qmd").write_text(
        "# 4. Architecture Governance\n", encoding="utf-8"
    )
    (book / "handbook-render" / "cards" / "web").mkdir(parents=True)
    (book / "handbook-render" / "cards" / "web" / "ch4-landscape-light.svg").write_text(CARD, encoding="utf-8")
    narration = tmp_path / "narration"
    narration.mkdir()
    (narration / "narration.wav").write_bytes(b"RIFF")
    sentences = [
        {"text": "At its center, the review checklist.", "start": 3.0, "end": 5.0},
        {"text": "What it is: a feedback system.", "start": 5.2, "end": 7.0},
        {"text": "The key idea: authority follows scope.", "start": 7.2, "end": 9.0},
        {"text": "Eleven sections cover it.", "start": 9.2, "end": 10.5},
    ]
    timings = {
        "seconds": 10.5,
        "scenes": [
            {"scene": 1, "start": 0.0, "end": 2.0, "sentences": [{"text": "A first sentence.", "start": 0, "end": 2}]},
            {"scene": 2, "start": 3.0, "end": 10.5, "sentences": sentences},
        ],
    }
    (narration / "timings.json").write_text(json.dumps(timings), encoding="utf-8")
    return book, narration


def test_compose_shows_the_card_and_reveals_its_parts_in_order(tmp_path: Path) -> None:
    book, narration = _inputs(tmp_path)
    out = tmp_path / "project"
    command = ["compose", str(book), "--video", "ch04-governance", "--narration", str(narration), "--out", str(out)]
    assert cli.main(command) == 0
    page = (out / "index.html").read_text(encoding="utf-8")
    assert 'class="clip scene refcard"' in page
    delays = {
        part: float(delay)
        for part, delay in re.findall(
            r'data-part="([^"]+)" data-df-step="\d+" style="animation: \w+ [^ ]+ [^ ]+ ([\d.]+)s', page
        )
    }
    assert delays["header"] < delays["main"] < delays["panel-info"] < delays["panel-takeaways"] < delays["sections"]
    assert 'id="s02-ch4-main"' in page  # ids prefixed per scene


def test_compose_reports_an_unknown_part_or_a_missing_card(tmp_path: Path) -> None:
    book, narration = _inputs(tmp_path, SCRIPT.replace("sections @sections", "ghost @sections"))
    result = cli.compose_command(book, "ch04-governance", narration, tmp_path / "a")
    assert [p.code for p in result.problems] == ["bad-script"]
    assert "ghost" in result.problems[0].message
    book, narration = _inputs(tmp_path / "b", SCRIPT.replace("card: ch4", "card: missing"))
    result = cli.compose_command(book, "ch04-governance", narration, tmp_path / "c")
    assert [p.code for p in result.problems] == ["bad-script"]
    assert "missing-landscape-light.svg not found" in result.problems[0].message
    assert "book-html.zip" in result.problems[0].message


def test_where_a_source_keeps_its_cards(tmp_path: Path) -> None:
    (tmp_path / "book").mkdir()
    (tmp_path / "book" / "book.yaml").write_text(BOOK, encoding="utf-8")
    book = sources.read(tmp_path / "book")
    assert book.card("ch3") == tmp_path / "book" / "handbook-render/cards/web/ch3-landscape-light.svg"
    (tmp_path / "course").mkdir()
    (tmp_path / "course" / "mediaforge.yaml").write_text('title: "Course"\n', encoding="utf-8")
    assert sources.read(tmp_path / "course").card("intro") == tmp_path / "course" / "cards" / "intro.svg"
    (tmp_path / "course" / "mediaforge.yaml").write_text(
        'title: "Course"\ncards:\n  folder: site/cards\n  file: "{name}-light.svg"\n', encoding="utf-8"
    )
    assert sources.read(tmp_path / "course").card("intro") == tmp_path / "course" / "site/cards/intro-light.svg"
