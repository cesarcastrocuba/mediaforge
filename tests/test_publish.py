"""`mediaforge publish`: release assets, media.lock.json, podcast feed (MF-DEC-008, 011, 012)."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from test_pipeline import _settings
from test_validate import FakeProbe, built  # noqa: F401  (the fixture)

from mediaforge import cli, media, publish
from mediaforge.config import Publish, Settings

NOW = datetime(2026, 12, 20, 10, 0, tzinfo=UTC)


class FakeGh:
    def __init__(self, fail: str = "") -> None:
        self.calls: list[list[str]] = []
        self.fail = fail

    def __call__(self, args: Sequence[str]) -> tuple[int, str]:
        self.calls.append(list(args))
        if self.fail and self.fail in args:
            return 1, f"{self.fail} failed"
        if args[:2] == ["release", "view"]:
            return 0, json.dumps({"tagName": "v6.1.4"})
        return 0, ""


def _with(root: Path, **publish_values: str) -> Settings:
    settings = _settings(root)
    return Settings(
        sources=settings.sources, voice=settings.voice, output=settings.output, publish=Publish(**publish_values)
    )


def test_without_yes_nothing_is_uploaded(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, _ = built
    fake = FakeGh()
    result = publish.publish(["example"], _settings(root), root=root, run=fake, probe=FakeProbe())
    assert "dry-run" in [p.code for p in result.problems]
    assert not any(c[:2] == ["release", "upload"] for c in fake.calls)
    assert not (root / "books" / "handbook-example-architecture" / media.FILE).exists()


def test_publish_uploads_and_writes_the_index_feed_and_description(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, out = built
    fake = FakeGh()
    settings = _with(
        root, author="The Author", owner_email="author@example.org", podcast_image="https://example.org/cover.png"
    )
    result = publish.publish(["example"], settings, root=root, yes=True, run=fake, probe=FakeProbe(), now=NOW)
    assert [p.code for p in result.problems if p.severity.value != "info"] == ["no-commit"]
    upload = next(c for c in fake.calls if c[:2] == ["release", "upload"])
    assert upload[2] == "v6.1.4" and upload[-3:] == ["--repo", "someone/handbook-example", "--clobber"]
    assert sorted(Path(p).name for p in upload[3:-3]) == [
        "en-overview.jpg",
        "en-overview.mp3",
        "en-overview.mp4",
        "en-overview.vtt",
    ]
    repo = root / "books" / "handbook-example-architecture"
    lock = media.read(repo / media.FILE)
    assert media.problems(lock) == []
    video = lock["videos"][0]
    assert video["id"] == "en/overview" and video["subject"] == {"kind": "overview"}
    assert (
        video["files"]["mp4"] == "https://github.com/someone/handbook-example/releases/download/v6.1.4/en-overview.mp4"
    )
    manifest = json.loads((out / "manifest.json").read_text())
    assert video["sha256"]["mp4"] == manifest["files"]["video.mp4"]
    rss = ET.fromstring((repo / "podcast" / "en.xml").read_text())
    item = rss.find("channel/item")
    assert item is not None and item.find("enclosure").get("url").endswith("en-overview.mp3")  # type: ignore[union-attr]
    assert "Narrated with a voice generated" in (out / "youtube.txt").read_text()
    # The feed's address goes in the links, and the captions next to the script (HF-DEC-021).
    assert lock["links"] == {"feed": "https://raw.githubusercontent.com/someone/handbook-example/HEAD/podcast/en.xml"}
    assert (repo / "video" / "overview" / "captions.vtt").read_bytes() == (out / "captions.vtt").read_bytes()


def test_links_command_sets_and_keeps_links(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, _ = built
    repo = root / "books" / "handbook-example-architecture"
    settings = _settings(root)
    assert (
        publish.links_command(["example"], settings, {"spotify": "https://x"}, root=root).problems[0].code == "no-lock"
    )
    media.write(repo / media.FILE, media.empty())
    assert not publish.links_command(["example"], settings, {"spotify": "http://x"}, root=root).ok
    assert cli.main(["links", str(repo), "--root", str(root), "--spotify", "https://open.spotify.com/show/x"]) == 0
    assert media.read(repo / media.FILE)["links"] == {"spotify": "https://open.spotify.com/show/x"}
    assert cli.main(["links", str(repo), "--root", str(root), "--spotify", ""]) == 0
    assert "links" not in media.read(repo / media.FILE)


def test_publish_stops_on_an_invalid_video_or_a_failed_upload(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, _ = built
    bad = publish.publish(["example"], _settings(root), root=root, yes=True, run=FakeGh(), probe=FakeProbe(lufs=-25.0))
    assert bad.problems[-1].code == "not-valid"
    failed = publish.publish(
        ["example"], _settings(root), root=root, yes=True, run=FakeGh(fail="upload"), probe=FakeProbe()
    )
    assert "upload-failed" in [p.code for p in failed.problems]
    norel = publish.publish(
        ["example"], _settings(root), root=root, yes=True, run=FakeGh(fail="view"), probe=FakeProbe()
    )
    assert "no-release" in [p.code for p in norel.problems]


def test_the_feed_lists_only_episodes_of_its_language() -> None:
    lock = {
        "videos": [
            {
                "id": "en/overview",
                "language": "en",
                "title": "A & B",
                "seconds": 61.6,
                "files": {"mp3": "https://x/a.mp3"},
            },
            {"id": "es/overview", "language": "es", "title": "C", "seconds": 60, "files": {"mp3": "https://x/c.mp3"}},
            {"id": "en/ch01", "language": "en", "title": "D", "seconds": 60, "files": {"mp4": "https://x/d.mp4"}},
        ]
    }
    book = publish.Book("Book", "Summary", "https://site/", "o/r")
    text = publish.feed(lock, book, Settings(), "en", NOW)
    rss = ET.fromstring(text)
    titles = [t.text for t in rss.iter("title")]
    assert titles == ["Book", "A & B"]
    assert rss.find("channel/item/{http://www.itunes.com/dtds/podcast-1.0.dtd}duration").text == "62"  # type: ignore[union-attr]


def test_gh_missing_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(publish.shutil, "which", lambda name: None)
    assert publish.gh(["release", "view"])[0] == 127


def test_cli_publish_dry_run(built: tuple[Path, Path], capsys: pytest.CaptureFixture[str]) -> None:  # noqa: F811
    root, _ = built
    code = cli.main(["publish", "nothing", "--root", str(root), "--json"])
    assert code == 1 and json.loads(capsys.readouterr().out)["command"] == "publish"


def test_publish_draws_the_cover_and_points_the_feed_at_it(built: tuple[Path, Path]) -> None:  # noqa: F811
    pytest.importorskip("PIL")
    from PIL import Image

    root, _ = built
    settings = _with(root, author="The Author", owner_email="author@example.org")
    result = publish.publish(["example"], settings, root=root, yes=True, run=FakeGh(), probe=FakeProbe(), now=NOW)
    assert "feed-incomplete" not in [p.code for p in result.problems]
    repo = root / "books" / "handbook-example-architecture"
    with Image.open(repo / "podcast" / "cover.png") as cover:
        assert cover.size == (3000, 3000)
    rss = ET.fromstring((repo / "podcast" / "en.xml").read_text())
    image = rss.find(f"channel/{{{publish.ITUNES}}}image")
    assert image is not None
    assert image.get("href") == "https://raw.githubusercontent.com/someone/handbook-example/HEAD/podcast/cover.png"
    owner = rss.find(f"channel/{{{publish.ITUNES}}}owner")
    assert owner is not None and [child.text for child in owner] == ["The Author", "author@example.org"]


def test_cover_url_prefers_the_setting_and_needs_a_repository() -> None:
    book = publish.Book("Book", "Summary", "https://site/", "o/r")
    assert publish.cover_url(book, Settings()) == "https://raw.githubusercontent.com/o/r/HEAD/podcast/cover.png"
    given = Settings(publish=Publish(podcast_image="https://cdn/c.png"))
    assert publish.cover_url(book, given) == "https://cdn/c.png"
    assert publish.cover_url(publish.Book("Book", "Summary", "https://site/"), Settings()) == ""


def _timings(*scenes: tuple[str, float, float]) -> dict[str, object]:
    return {
        "seconds": scenes[-1][2],
        "scenes": [{"title": title, "start": start, "end": end} for title, start, end in scenes],
    }


def test_youtube_chapters_follow_the_scenes_on_the_video_clock() -> None:
    timings = _timings(("Title", 0.0, 8.0), ("Purpose", 8.5, 30.0), ("Example", 30.5, 70.0), ("Close", 70.5, 74.0))
    assert publish.youtube_chapters(timings, intro=1.2, outro=1.5) == [
        "0:00 Introduction",
        "0:10 Purpose",
        "0:32 Example",
    ]  # the 5-second closing joins the example


def test_youtube_chapters_last_at_least_ten_seconds_and_need_three() -> None:
    timings = _timings(("Title", 0.0, 7.0), ("Six parts", 7.5, 12.0), ("Example", 12.5, 40.0), ("Last", 40.5, 75.0))
    # Six parts would start at 0:08, too soon after 0:00: it starts at 0:10 instead, and Example
    # (from 0:12) has to wait until 0:20, still inside its scene.
    assert publish.youtube_chapters(timings, intro=1.0) == [
        "0:00 Introduction",
        "0:10 Six parts",
        "0:20 Example",
        "0:42 Last",
    ]
    assert publish.youtube_chapters(_timings(("Title", 0.0, 20.0), ("Close", 20.5, 40.0)), intro=0.0) == []
    assert publish.youtube_chapters({"seconds": 9.0, "scenes": [{"start": 0.0, "end": 9.0}]}, intro=0.0) == []


def test_the_first_youtube_chapter_takes_its_name_from_the_setting() -> None:
    timings = _timings(("Title", 0.0, 12.0), ("Two", 12.5, 30.0), ("Three", 30.5, 60.0))
    assert publish.youtube_chapters(timings, intro=0.0, first="Introducción")[0] == "0:00 Introducción"


def test_episodes_follow_apple_titles_numbers_and_serial_order(tmp_path: Path) -> None:
    (tmp_path / "ch").mkdir()
    (tmp_path / "ch" / "ch17.qmd").write_text('---\ntitle: "17. Code Quality"\n---\n\nText\n', encoding="utf-8")
    (tmp_path / "ch" / "ch02.qmd").write_text("# 2. Design Principles {#sec-x}\n", encoding="utf-8")
    lock = {
        "videos": [
            {
                "id": "en/overview",
                "subject": {"kind": "overview"},
                "language": "en",
                "title": "Book: overview",
                "seconds": 90,
                "files": {"mp3": "https://x/o.mp3"},
            },
            {
                "id": "en/ch02",
                "subject": {"kind": "chapter", "source": "ch/ch02.qmd"},
                "language": "en",
                "title": "Book: chapter 2, Design Principles",
                "seconds": 80,
                "files": {"mp3": "https://x/2.mp3"},
            },
            {
                "id": "en/ch17",
                "subject": {"kind": "chapter", "source": "ch/ch17.qmd"},
                "language": "en",
                "title": "Book: chapter 17, Code Quality",
                "seconds": 80,
                "files": {"mp3": "https://x/17.mp3"},
            },
        ]
    }
    book = publish.Book("Book", "Summary", "https://site/", "o/r")
    settings = Settings()
    rss = ET.fromstring(publish.feed(lock, book, settings, "en", NOW, heads=publish.headings(tmp_path, lock)))
    it = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"
    assert rss.find(f"channel/{it}type").text == "serial"  # type: ignore[union-attr]
    items = rss.findall("channel/item")
    assert [i.findtext("title") for i in items] == ["Trailer", "Design Principles", "Code Quality"]
    assert [i.findtext(f"{it}episode") for i in items] == [None, "2", "17"]
    assert [i.findtext(f"{it}episodeType") for i in items] == ["trailer", "full", "full"]
    assert items[1].findtext("description") == settings.publish.disclosure


def test_feed_texts_come_from_the_settings() -> None:
    lock = {
        "videos": [
            {
                "id": "en/a",
                "subject": {"kind": "chapter", "source": "a.qmd"},
                "language": "en",
                "title": "Book: chapter 3, Tactics",
                "seconds": 60,
                "files": {"mp3": "https://x/a.mp3"},
            }
        ]
    }
    book = publish.Book("Book", "Sum", "https://site/", "o/r")
    pub = replace(
        Settings().publish,
        episode_title="{number}. {name}",
        episode_description="Chapter {number} of {book}: {site}",
        podcast_description="{summary}!",
        podcast_type="episodic",
    )
    settings = replace(Settings(), publish=pub)
    rss = ET.fromstring(publish.feed(lock, book, settings, "en", NOW, heads={"en/a": "3. Tactics"}))
    item = rss.find("channel/item")
    assert item is not None and item.findtext("title") == "3. Tactics"
    assert item.findtext("description") == "Chapter 3 of Book: https://site/"
    assert rss.findtext("channel/description") == "Sum!"
    assert rss.findtext("channel/{http://www.itunes.com/dtds/podcast-1.0.dtd}type") == "episodic"


def test_a_heading_without_a_number_keeps_the_title() -> None:
    video = {"id": "en/x", "subject": {"kind": "case"}, "title": "A case"}
    book = publish.Book("Book", "Sum", "https://site/", "o/r")
    assert publish.episode(video, "", book, Settings())[:3] == ("A case", Settings().publish.disclosure, None)
