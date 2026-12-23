"""Chapter videos: a book's figure revealed part by part as the narration names each part."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from mediaforge import cli
from mediaforge import figure as figures
from mediaforge.compose import _staged_svg, chapter_heading, time_steps

DOT = """digraph G {
 rankdir=LR;
 req [label="Requirement"];
 dec [class="focal", label="Decision"];
 rev [label="Review"];
 req->dec; dec->rev;
}
"""

CHAPTER = """# 3. Architecture Decisions {#sec-decisions}

Some text.

![Figure 3.3 — From requirement to review](../../assets/diagrams/rendered/ch03-flow.png){#fig-3-3 width="100%"}
"""

SCRIPT = """---
book: example-handbook
subject:
  kind: chapter
  source: manuscript/chapters/ch03-decisions.qmd
status: approved
---

## 1. Title

- layout: title
- caption: Why and how decisions are recorded.

A first sentence.

## 2. The flow

- layout: figure
- figure: ch03-flow
- reveal: req @requirement | dec @decision | rev @review

Start with a requirement. Then record the decision and review it.
"""

BOOK = """title: "Example Handbook"
catalog:
  summary: "A practical handbook."
repository:
  url: "https://github.com/someone/handbook-example"
"""

needs_graphviz = pytest.mark.skipif(shutil.which("dot") is None, reason="Graphviz is not installed")


def test_parse_reveal_reads_names_and_cues() -> None:
    steps = figures.parse_reveal("d n1 @driver | s | a->b @verify")
    assert [(s.names, s.cue) for s in steps] == [(["d", "n1"], "driver"), (["s"], ""), (["a->b"], "verify")]
    with pytest.raises(ValueError):
        figures.parse_reveal("@lonely")


def test_caption_and_heading_come_from_the_chapter() -> None:
    assert figures.caption(CHAPTER, "ch03-flow") == ("3.3", "From requirement to review")
    assert figures.caption(CHAPTER, "other") == ("", "")
    assert chapter_heading(CHAPTER) == "3. Architecture Decisions"


def test_steps_appear_on_their_cue_or_spread_in_order() -> None:
    scene = {
        "start": 10.0,
        "end": 20.0,
        "sentences": [{"text": "Start with a requirement and then review it.", "start": 10.0, "end": 14.0}],
    }
    steps = figures.parse_reveal("a @requirement | b | c @review")
    time_steps(steps, scene, "")
    assert 10.0 < steps[0].at < steps[2].at < 14.0
    assert steps[1].at >= steps[0].at  # no cue: spread, never before the step before it


def test_staged_svg_times_every_part_and_glows_new_nodes() -> None:
    svg = (
        '<svg viewBox="0 0 10 10"><g id="s-node1" class="node" data-df-step="1" data-df-part="a"></g>'
        '<g id="s-node2" class="node" data-df-step="1" data-df-part="b"></g>'
        '<g id="s-edge1" class="edge" data-df-step="1" data-df-part="a-&gt;b"><title>a-&gt;b</title>'
        '<path fill="none" d="M0,0C1,1 2,2 3,3"/><polygon points="1,1 2,2 3,1"/></g>'
        '<g id="s-node3" class="node" data-df-step="0" data-df-part="c"></g></svg>'
    )
    staged = _staged_svg(figures.Figure("x", svg, []), {0: 0.8, 1: 3.25})
    # Nodes pop in and glow; parts of one step follow each other.
    assert 'data-df-part="a" style="animation: pop 0.6s cubic-bezier(.2,.7,.2,1) 3.25s both, glow' in staged
    assert 'data-df-part="b" style="animation: pop 0.6s cubic-bezier(.2,.7,.2,1) 3.40s both, glow' in staged
    # An edge draws its line from tail to head, then shows its arrowhead.
    assert (
        'data-df-part="a-&gt;b" style="animation: fade 0.01s linear 3.55s both; animation-play-state: paused"' in staged
    )
    assert (
        '<path pathLength="1" fill="none" d="M0,0C1,1 2,2 3,3" style="stroke-dasharray: 1; animation: draw 0.7s ease-in-out 3.55s both; animation-play-state: paused"/>'
        in staged
    )
    assert (
        '<polygon points="1,1 2,2 3,1" style="animation: fade 0.2s linear 4.15s both; animation-play-state: paused"/>'
        in staged
    )
    # What is there from the start fades in, all at once.
    assert (
        'data-df-part="c" style="animation: reveal 0.6s cubic-bezier(.2,.7,.2,1) 0.80s both; animation-play-state: paused"'
        in staged
    )


def test_staged_svg_without_effects_fades_each_step_in_at_once() -> None:
    svg = (
        '<svg><g class="node" data-df-step="1" data-df-part="a"></g><g class="node" data-df-step="1" data-df-part="b"></g>'
        '<g class="edge" data-df-step="1" data-df-part="a-&gt;b"><path d="M0,0"/></g></svg>'
    )
    staged = _staged_svg(figures.Figure("x", svg, []), {0: 0.5, 1: 2.0}, effects=False)
    assert staged.count("reveal 0.6s cubic-bezier(.2,.7,.2,1) 2.00s both") == 3
    assert "pop" not in staged and "draw" not in staged and "pathLength" not in staged


def test_staged_svg_delays_are_on_the_videos_clock() -> None:
    # HyperFrames seeks animations on SVG elements on the video's clock, not the clip's.
    svg = '<svg><g class="node" data-df-step="1" data-df-part="a"></g></svg>'
    staged = _staged_svg(figures.Figure("x", svg, []), {0: 0.5, 1: 2.0}, origin=40.0)
    assert "pop 0.6s cubic-bezier(.2,.7,.2,1) 42.00s both" in staged


def test_staged_svg_is_the_same_every_time() -> None:
    svg = '<svg><g class="node" data-df-step="1" data-df-part="a"></g><g class="edge" data-df-step="1" data-df-part="a-&gt;a"><path d="M0,0"/></g></svg>'
    figure = figures.Figure("x", svg, [])
    assert _staged_svg(figure, {0: 0.5, 1: 2.0}) == _staged_svg(figure, {0: 0.5, 1: 2.0})


def _inputs(tmp_path: Path, script: str = SCRIPT) -> tuple[Path, Path]:
    book = tmp_path / "book"
    (book / "video" / "ch03-decisions").mkdir(parents=True)
    (book / "video" / "ch03-decisions" / "script.md").write_text(script, encoding="utf-8")
    (book / "book.yaml").write_text(BOOK, encoding="utf-8")
    (book / "manuscript" / "chapters").mkdir(parents=True)
    (book / "manuscript" / "chapters" / "ch03-decisions.qmd").write_text(CHAPTER, encoding="utf-8")
    (book / "assets" / "diagrams" / "src").mkdir(parents=True)
    (book / "assets" / "diagrams" / "src" / "ch03-flow.dot").write_text(DOT, encoding="utf-8")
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


@needs_graphviz
def test_compose_draws_the_books_figure_and_reveals_it(tmp_path: Path) -> None:
    book, narration = _inputs(tmp_path)
    out = tmp_path / "project"
    command = ["compose", str(book), "--video", "ch03-decisions", "--narration", str(narration), "--out", str(out)]
    assert cli.main(command) == 0
    page = (out / "index.html").read_text(encoding="utf-8")
    assert "<h1" in page and "3. Architecture Decisions</h1>" in page
    assert "Why and how decisions are recorded." in page
    assert "Figure 3.3 · From requirement to review" in page
    steps = {part: int(step) for step, part in re.findall(r'data-df-step="(\d+)" data-df-part="([^"]+)"', page)}
    assert (steps["req"], steps["dec"], steps["rev"], steps["dec-&gt;rev"]) == (1, 2, 3, 3)
    delays = {
        part: float(delay)
        for part, delay in re.findall(r'data-df-part="([^"]+)" style="animation: \w+ [^ ]+ [^ ]+ ([\d.]+)s', page)
    }
    assert delays["req"] < delays["dec"] < delays["rev"]
    assert delays["rev"] <= delays["dec-&gt;rev"] <= delays["rev"] + 0.5  # an edge comes with its later end
    assert 'id="s02-node1"' in page  # ids prefixed per scene


@needs_graphviz
def test_compose_reports_an_unknown_part_or_figure(tmp_path: Path) -> None:
    book, narration = _inputs(tmp_path, SCRIPT.replace("rev @review", "ghost @review"))
    result = cli.compose_command(book, "ch03-decisions", narration, tmp_path / "a")
    assert [p.code for p in result.problems] == ["bad-script"]
    assert "ghost" in result.problems[0].message and "rev" in result.problems[0].message
    book, narration = _inputs(tmp_path / "b", SCRIPT.replace("figure: ch03-flow", "figure: missing"))
    result = cli.compose_command(book, "ch03-decisions", narration, tmp_path / "c")
    assert [p.code for p in result.problems] == ["bad-script"]


def test_figure_names_of_a_script() -> None:
    fields = [{"layout": "title"}, {"layout": "figure", "figure": "ch03-flow"}, {"layout": "list"}]
    assert figures.names(fields) == ["ch03-flow"]


def test_a_late_first_step_appears_with_the_scene() -> None:
    # The chapter 4 video: the figure stayed empty for 16 s until the first part was named.
    scene = {
        "start": 10.0,
        "end": 40.0,
        "sentences": [
            {"text": "A long introduction that names no part of the figure at all.", "start": 10.0, "end": 26.0},
            {"text": "Then the brief and the review.", "start": 26.4, "end": 30.0},
        ],
    }
    steps = figures.parse_reveal("b @brief | q @review")
    time_steps(steps, scene, "")
    assert steps[0].at == 10.0
    assert steps[1].at > 26.4
