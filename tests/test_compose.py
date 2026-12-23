"""`mediaforge compose` turns a script and its narration into a HyperFrames page."""

from __future__ import annotations

import json
from pathlib import Path

from mediaforge import cli
from mediaforge.compose import INTRO, OUTRO, Item, late_starts, parse_items, read_book, time_items
from mediaforge.script import parse

SCRIPT = """---
book: example-handbook
subject:
  kind: overview
status: approved
---

## 1. Title

- layout: title

A first sentence.

## 2. Parts

- layout: diagram
- shape: flow
- screen: Requirement | *Decision: recorded @record | Review
- caption: Every chapter ends with a checklist.

Start with a requirement. Then record the decision and review it.
"""

BOOK = """title: "Example Handbook"
catalog:
  summary: "A practical handbook."
repository:
  url: "https://github.com/someone/handbook-example"
"""


def _inputs(tmp_path: Path, script: str = SCRIPT) -> tuple[Path, Path]:
    book = tmp_path / "book"
    (book / "video" / "overview").mkdir(parents=True)
    (book / "video" / "overview" / "script.md").write_text(script, encoding="utf-8")
    (book / "book.yaml").write_text(BOOK, encoding="utf-8")
    narration = tmp_path / "narration"
    narration.mkdir()
    (narration / "narration.wav").write_bytes(b"RIFF")
    sentences = [
        {"text": "Start with a requirement.", "start": 3.0, "end": 5.0},
        {"text": "Then record the decision and review it.", "start": 5.4, "end": 9.0},
    ]
    timings = {
        "seconds": 9.0,
        "scenes": [
            {"scene": 1, "start": 0.0, "end": 2.0, "sentences": [{"text": "A first sentence.", "start": 0, "end": 2}]},
            {"scene": 2, "start": 3.0, "end": 9.0, "sentences": sentences},
        ],
    }
    (narration / "timings.json").write_text(json.dumps(timings), encoding="utf-8")
    return book, narration


def test_parse_items_reads_highlight_detail_and_cue():
    items = parse_items("Requirement | *Decision: recorded @record | Review")
    assert items == [
        Item("Requirement"),
        Item("Decision", "recorded", "record", True),
        Item("Review"),
    ]


def test_read_book_finds_title_summary_and_site(tmp_path: Path):
    path = tmp_path / "book.yaml"
    path.write_text(BOOK, encoding="utf-8")
    book = read_book(path)
    assert (book.title, book.summary) == ("Example Handbook", "A practical handbook.")
    assert book.site == "https://someone.github.io/handbook-example/"


def test_items_appear_when_their_cue_is_spoken_and_in_order():
    items = parse_items("Requirement | Decision @record | Review | Unspoken")
    scene = {
        "start": 3.0,
        "end": 9.0,
        "sentences": [
            {"text": "Start with a requirement.", "start": 3.0, "end": 5.0},
            {"text": "Then record the decision and review it.", "start": 5.4, "end": 9.0},
        ],
    }
    time_items(items, scene, "")
    assert 4.0 < items[0].at < 5.0  # "requirement" late in the first sentence
    assert 5.4 < items[1].at < items[2].at < 9.0
    assert items[3].at >= items[2].at


def test_an_item_appears_on_its_own_cue_even_before_the_item_to_its_left():
    items = parse_items("Enterprise @provides | Solutions @Start")
    scene = {
        "start": 3.0,
        "end": 9.0,
        "sentences": [
            {"text": "Start with solutions.", "start": 3.0, "end": 5.0},
            {"text": "This book provides the context.", "start": 5.4, "end": 9.0},
        ],
    }
    time_items(items, scene, "")
    assert items[1].at < 4.0 < 5.4 < items[0].at


def test_compose_writes_a_page_with_scenes_audio_and_fonts(tmp_path: Path):
    book, narration = _inputs(tmp_path)
    out = tmp_path / "project"
    assert cli.main(["compose", str(book), "--narration", str(narration), "--out", str(out), "--json"]) == 0
    page = (out / "index.html").read_text(encoding="utf-8")
    assert page.count('class="clip scene') == 2
    assert 'data-composition-id="main"' in page and 'src="narration.wav"' in page
    assert "Example Handbook" in page and "https://someone.github.io/handbook-example/" in page
    assert 'class="item box hl flow"' in page and "Every chapter ends with a checklist." in page
    assert "gsap" not in page.lower()
    assert (out / "fonts" / "Inter-Bold.woff2").stat().st_size > 10_000
    assert (out / "narration.wav").read_bytes() == b"RIFF"


def test_compose_starts_the_narration_after_a_short_intro(tmp_path: Path):
    book, narration = _inputs(tmp_path)
    out = tmp_path / "project"
    assert cli.main(["compose", str(book), "--narration", str(narration), "--out", str(out)]) == 0
    page = (out / "index.html").read_text(encoding="utf-8")
    assert f'src="narration.wav" data-start="{INTRO}"' in page
    assert (
        f'data-composition-id="main" data-no-timeline data-start="0" data-duration="{round(INTRO + 9.0 + OUTRO, 3)}"'
        in page
    )
    captions = (out / "captions.vtt").read_text(encoding="utf-8")
    assert "00:00:01.200 --> " in captions  # the first sentence starts after the intro


def test_compose_refuses_drafts_and_unknown_layouts(tmp_path: Path):
    book, narration = _inputs(tmp_path, SCRIPT.replace("status: approved", "status: draft"))
    assert cli.main(["compose", str(book), "--narration", str(narration), "--out", str(tmp_path / "a")]) == 1
    book, narration = _inputs(tmp_path / "b", SCRIPT.replace("layout: diagram", "layout: poster"))
    assert cli.main(["compose", str(book), "--narration", str(narration), "--out", str(tmp_path / "c")]) == 1


def test_compose_refuses_a_script_without_a_subject(tmp_path: Path) -> None:
    book, narration = _inputs(tmp_path, SCRIPT.replace("subject:\n  kind: overview\n", ""))
    result = cli.compose_command(book, "overview", narration, tmp_path / "project")
    assert [p.code for p in result.problems] == ["bad-subject"]


def test_captions_follow_the_heard_words_when_timed(tmp_path: Path) -> None:
    book, narration = _inputs(tmp_path)
    timings = json.loads((narration / "timings.json").read_text())
    for scene in timings["scenes"]:
        texts = " ".join(s["text"] for s in scene["sentences"]).split()
        scene["words"] = [
            {"text": w, "start": scene["start"] + i * 0.3, "end": scene["start"] + i * 0.3 + 0.2}
            for i, w in enumerate(texts)
        ]
    (narration / "timings.json").write_text(json.dumps(timings), encoding="utf-8")
    cli.compose_command(book, "overview", narration, tmp_path / "project")
    vtt = (tmp_path / "project" / "captions.vtt").read_text()
    assert f"{INTRO + 3.0:06.3f}"[:5] in vtt.split("\n\n")[2]  # the second scene's cue starts on its first word


def test_a_late_first_item_appears_with_the_scene():
    items = parse_items("Decision @record")
    scene = {
        "start": 3.0,
        "end": 20.0,
        "sentences": [{"text": "A long sentence first, and only then record it.", "start": 3.0, "end": 20.0}],
    }
    time_items(items, scene, "")
    assert items[0].at == 3.0


def test_late_starts_names_scenes_whose_first_part_is_spoken_late():
    intro = " ".join(["word"] * 20)
    script = parse(
        "## 1. Title\n\n- layout: title\n\nHello.\n\n"
        "## 2. Late figure\n\n- layout: figure\n- figure: f\n- reveal: b @brief | q\n\n"
        f"{intro} and then the brief.\n\n"
        "## 3. Early list\n\n- screen: Source | Measure\n\nSource first, measure after.\n"
    )
    found = late_starts(script)
    assert len(found) == 1 and found[0].startswith("scene 2:") and "'brief'" in found[0]
