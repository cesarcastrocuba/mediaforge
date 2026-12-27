"""`media.lock.json` (MF-DEC-012): one entry per published video, read by the book sites."""

from __future__ import annotations

from pathlib import Path

from mediaforge import media

BASE = "https://github.com/someone/handbook-example/releases/download/media-en-overview-1"


def _item(folder: str = "overview", **meta: str) -> dict:
    return media.entry(
        folder=folder,
        meta={"language": "en", "subject.kind": "overview", **meta},
        title="Example Handbook: overview",
        seconds=120.34,
        files={"mp4": f"{BASE}/video.mp4", "mp3": f"{BASE}/narration.mp3"},
        sha256={"mp4": "a" * 64, "mp3": "b" * 64},
        script_commit="c" * 40,
    )


def test_entries_are_added_replaced_and_sorted(tmp_path: Path) -> None:
    path = tmp_path / media.FILE
    lock = media.read(path)
    assert lock == media.empty()
    chapter = _item("ch01-intro", **{"subject.kind": "chapter", "subject.source": "manuscript/chapters/ch01.qmd"})
    lock = media.upsert(media.upsert(lock, _item()), chapter)
    lock = media.upsert(lock, {**_item(), "title": "Renamed"})
    assert [v["id"] for v in lock["videos"]] == ["en/ch01-intro", "en/overview"]
    assert lock["videos"][1]["title"] == "Renamed" and lock["videos"][1]["seconds"] == 120.3
    assert lock["videos"][0]["subject"] == {"kind": "chapter", "source": "manuscript/chapters/ch01.qmd"}
    media.write(path, lock)
    assert media.read(path) == lock
    assert media.problems(lock) == []


def test_problems_name_what_a_reader_would_trip_on() -> None:
    assert media.problems({"schema": "other"})[0].startswith("schema is 'other'")
    bad = {**_item(), "files": {"mp4": "http://x/video.mp4", "gif": "https://x/a.gif", "vtt": "https://x/c.vtt"}}
    wrong_kind = {**_item(), "id": "en/x", "subject": {"kind": "trailer"}}
    lock = {"schema": media.SCHEMA, "videos": [bad, {"id": "en/y"}, wrong_kind, _item(), _item()]}
    found = media.problems(lock)
    assert "en/overview: mp4 is not an https URL" in found
    assert "en/overview: unknown file 'gif'" in found
    assert "en/overview: vtt has no sha256" in found
    assert any(p.startswith("en/y: missing subject") for p in found)
    assert any(p.startswith("en/x: subject.kind 'trailer'") for p in found)
    assert "en/overview: listed twice" in found
    no_media = {**_item(), "files": {"vtt": "https://x/c.vtt"}, "sha256": {"vtt": "d" * 64}}
    assert media.problems({"schema": media.SCHEMA, "videos": [no_media]}) == ["en/overview: neither an mp4 nor an mp3"]
    assert "youtube" in media.entry(**{**_entry_args(), "youtube": "https://youtu.be/x"})


def _entry_args() -> dict:
    return {
        "folder": "overview",
        "meta": {"subject.kind": "case", "subject.companion": "bank"},
        "title": "t",
        "seconds": 1,
        "files": {},
        "sha256": {},
        "script_commit": "c",
    }


def test_links_survive_new_videos_and_can_be_set_or_removed() -> None:
    lock = media.set_links(
        media.empty(), {"feed": "https://e.org/en.xml", "spotify": "https://open.spotify.com/show/x"}
    )
    lock = media.upsert(lock, _item())
    assert lock["links"] == {"feed": "https://e.org/en.xml", "spotify": "https://open.spotify.com/show/x"}
    lock = media.set_links(lock, {"spotify": "", "apple": "https://podcasts.apple.com/p"})
    assert lock["links"] == {"feed": "https://e.org/en.xml", "apple": "https://podcasts.apple.com/p"}
    assert len(lock["videos"]) == 1 and media.problems(lock) == []
    assert "links" not in media.set_links(lock, {"feed": "", "apple": ""})


def test_links_problems() -> None:
    lock = {"schema": media.SCHEMA, "videos": [], "links": {"spotify": "http://x", "myspace": "https://x"}}
    assert media.problems(lock) == ["links: spotify is not an https URL", "links: unknown link 'myspace'"]
