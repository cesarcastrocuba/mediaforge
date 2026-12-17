"""Any source repository, not only a handbook (MF-DEC-015)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from mediaforge import cli, pipeline
from mediaforge import source as sources
from mediaforge.config import ConfigError, Settings, Sources, load
from mediaforge.script import subject_problems

needs_graphviz = pytest.mark.skipif(shutil.which("dot") is None, reason="Graphviz is not installed")

DESCRIPTOR = """# A course, not a book.
title: "Platform Engineering Course"
summary: "Ten short lessons on building an internal platform."
repository: "https://github.com/acme/platform-course"  # where publish uploads
language: en
figures:
  folder: diagrams
  style: classic
"""

LESSON = """# Lesson 2. Golden Paths

![Figure 2 — The golden path](diagrams/golden-path.png)
"""

DOT = """digraph G {
 need [label="Team need"];
 road [label="Golden path"];
 ship [label="Ship"];
 need->road; road->ship;
}
"""

SCRIPT = """---
book: platform-course
subject:
  kind: topic
  source: lessons/02-golden-paths.md
status: approved
---

## 1. Title

- layout: title
- caption: Make the right way the easy way.

A golden path is the paved way to ship.

## 2. The path

- layout: figure
- figure: golden-path
- reveal: need @need | road @path | ship @ship

Every team has a need. The golden path meets it. Then you ship.

## 3. Closing

- layout: closing

The whole lesson is in the course.
"""


def _course(root: Path) -> Path:
    repo = root / "platform-course"
    (repo / "video" / "lesson-02").mkdir(parents=True)
    (repo / "video" / "lesson-02" / "script.md").write_text(SCRIPT, encoding="utf-8")
    (repo / "mediaforge.yaml").write_text(DESCRIPTOR, encoding="utf-8")
    (repo / "lessons").mkdir()
    (repo / "lessons" / "02-golden-paths.md").write_text(LESSON, encoding="utf-8")
    (repo / "diagrams").mkdir()
    (repo / "diagrams" / "golden-path.dot").write_text(DOT, encoding="utf-8")
    return repo


def test_a_repository_describes_itself_in_mediaforge_yaml(tmp_path: Path) -> None:
    source = sources.read(_course(tmp_path))
    assert (source.title, source.summary) == (
        "Platform Engineering Course",
        "Ten short lessons on building an internal platform.",
    )
    assert source.repository == "acme/platform-course"
    assert source.site == "https://acme.github.io/platform-course/"  # from the repository by default
    assert source.figure("golden-path") == tmp_path / "platform-course" / "diagrams" / "golden-path.dot"
    assert source.style() == "classic"
    assert source.descriptor == "mediaforge.yaml"


def test_a_handbook_is_read_from_book_yaml_as_before(tmp_path: Path) -> None:
    (tmp_path / "book.yaml").write_text(
        'title: "Example Handbook"\ncatalog:\n  summary: "A practical handbook."\n'
        'repository:\n  url: "https://github.com/someone/handbook-example"\n',
        encoding="utf-8",
    )
    source = sources.read(tmp_path)
    assert (source.title, source.summary, source.repository) == (
        "Example Handbook",
        "A practical handbook.",
        "someone/handbook-example",
    )
    assert source.site == "https://someone.github.io/handbook-example/"
    assert source.figure("x") == tmp_path / "assets" / "diagrams" / "src" / "x.dot"
    assert source.style() == "transparent"  # DiagramForge's default without a render manifest


def test_mediaforge_yaml_wins_and_bad_descriptors_are_refused(tmp_path: Path) -> None:
    repo = _course(tmp_path)
    (repo / "book.yaml").write_text('title: "Not this one"\n', encoding="utf-8")
    assert sources.read(repo).title == "Platform Engineering Course"
    (repo / "mediaforge.yaml").write_text("summary: no title\n", encoding="utf-8")
    with pytest.raises(sources.SourceError, match="title is required"):
        sources.read(repo)
    (repo / "mediaforge.yaml").write_text('title: "T"\nfigures:\n  style: neon\n', encoding="utf-8")
    with pytest.raises(sources.SourceError, match="figures.style 'neon'"):
        sources.read(repo).style()
    with pytest.raises(sources.SourceError, match="neither mediaforge.yaml nor book.yaml"):
        sources.read(tmp_path / "empty")


def test_an_explicit_site_is_kept(tmp_path: Path) -> None:
    (tmp_path / "mediaforge.yaml").write_text('title: "T"\nsite: "https://example.org/course/"\n', encoding="utf-8")
    source = sources.read(tmp_path)
    assert (source.site, source.repository) == ("https://example.org/course/", "")


def test_sources_books_still_works_and_only_repositories_are_sources(tmp_path: Path) -> None:
    (tmp_path / "mediaforge.toml").write_text('[sources]\nbooks = "C:/GitHub"\n', encoding="utf-8")
    settings, origin = load(tmp_path, environ={}, user=tmp_path / "none.toml")
    assert settings.sources.repositories == "C:/GitHub"
    assert "sources.repositories" in origin
    settings, _ = load(tmp_path, environ={"MEDIAFORGE_SOURCES_BOOKS": "/srv/repos"}, user=tmp_path / "none.toml")
    assert settings.sources.repositories == "/srv/repos"
    with pytest.raises(ConfigError, match="reads only repository"):
        load(tmp_path, environ={"MEDIAFORGE_SOURCES_KIND": "folder"}, user=tmp_path / "none.toml")


def test_a_topic_video_needs_the_file_it_covers() -> None:
    assert subject_problems({"subject.kind": "topic", "subject.source": "lessons/02.md"}) == []
    assert subject_problems({"subject.kind": "topic"}) == ["a topic video needs subject.source, the file it covers"]


def test_any_source_repository_is_found_by_name(tmp_path: Path) -> None:
    repo = _course(tmp_path)
    settings = Settings(sources=Sources(repositories=str(tmp_path)))
    assert pipeline.find_book("course", settings, tmp_path) == repo
    assert pipeline.find_book(str(repo), settings, tmp_path) == repo


@needs_graphviz
def test_a_course_gets_a_video_like_a_book(tmp_path: Path) -> None:
    repo = _course(tmp_path)
    narration = tmp_path / "narration"
    narration.mkdir()
    (narration / "narration.wav").write_bytes(b"RIFF")
    scenes = [
        {"scene": 1, "start": 0.0, "end": 2.0, "sentences": [{"text": "A golden path.", "start": 0, "end": 2}]},
        {
            "scene": 2,
            "start": 3.0,
            "end": 8.0,
            "sentences": [
                {"text": "Every team has a need. The golden path meets it. Then you ship.", "start": 3, "end": 8}
            ],
        },
        {"scene": 3, "start": 9.0, "end": 10.0, "sentences": [{"text": "The whole lesson.", "start": 9, "end": 10}]},
    ]
    (narration / "timings.json").write_text(json.dumps({"seconds": 10.0, "scenes": scenes}), encoding="utf-8")
    out = tmp_path / "project"
    assert (
        cli.main(["compose", str(repo), "--video", "lesson-02", "--narration", str(narration), "--out", str(out)]) == 0
    )
    page = (out / "index.html").read_text(encoding="utf-8")
    assert "Platform Engineering Course" in page and "Lesson 2. Golden Paths</h1>" in page
    assert "https://acme.github.io/platform-course/" in page
    assert 'data-df-part="road"' in page and "Figure 2 · The golden path" in page
