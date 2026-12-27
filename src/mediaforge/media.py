"""``media.lock.json``: the index of a repository's published videos and audio (MF-DEC-012).

The counterpart of ``xrefs.lock.json``: ``mediaforge publish`` writes it to the book (or DocForge)
repository, HandbookForge and DocForge read it to show the video and audio buttons on the right
page. It holds links and checksums only; the files stay in the release (MF-DEC-008). See
``docs/media-lock.md``.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .script import SUBJECTS

FILE = "media.lock.json"
SCHEMA = "mediaforge.media-lock/1"
FILES = ("mp4", "poster", "vtt", "mp3")  # the release assets of one video
REQUIRED = ("id", "subject", "language", "title", "seconds", "files", "sha256", "script_commit")
# Where else the repository's audio and video can be followed, shown beside the overview (HF-DEC-021):
# the podcast feed, the show on Spotify and Apple Podcasts, and the YouTube playlist.
LINKS = ("feed", "spotify", "apple", "youtube")


def empty() -> dict[str, Any]:
    return {"schema": SCHEMA, "videos": []}


def entry(
    *,
    folder: str,
    meta: Mapping[str, str],
    title: str,
    seconds: float,
    files: Mapping[str, str],
    sha256: Mapping[str, str],
    script_commit: str,
    youtube: str = "",
) -> dict[str, Any]:
    """One video: ``id`` is ``<language>/<folder under video/>``, such as ``en/overview``."""
    language = meta.get("language", "en")
    subject = {"kind": meta["subject.kind"]}
    for key in ("source", "companion"):
        if meta.get(f"subject.{key}"):
            subject[key] = meta[f"subject.{key}"]
    item: dict[str, Any] = {
        "id": f"{language}/{folder}",
        "subject": subject,
        "language": language,
        "title": title,
        "seconds": round(float(seconds), 1),
        "files": dict(files),
        "sha256": dict(sha256),
        "script_commit": script_commit,
    }
    if youtube:
        item["youtube"] = youtube
    return item


def read(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return empty()
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def upsert(lock: Mapping[str, Any], item: Mapping[str, Any]) -> dict[str, Any]:
    """The lock with ``item`` added, or replacing the video of the same id; sorted by id."""
    videos = [v for v in lock.get("videos", []) if v.get("id") != item["id"]] + [dict(item)]
    return _with_links({"schema": SCHEMA, "videos": sorted(videos, key=lambda v: str(v["id"]))}, lock)


def _with_links(lock: dict[str, Any], source: Mapping[str, Any]) -> dict[str, Any]:
    links = source.get("links")
    if isinstance(links, Mapping) and links:
        lock["links"] = {key: links[key] for key in LINKS if links.get(key)}
    return lock


def set_links(lock: Mapping[str, Any], changes: Mapping[str, str]) -> dict[str, Any]:
    """The lock with ``changes`` applied to its ``links``: a value sets the link, ``""`` removes it."""
    links = {**(lock.get("links") or {}), **changes}
    out: dict[str, Any] = {"schema": lock.get("schema", SCHEMA), "videos": list(lock.get("videos", []))}
    return _with_links(out, {"links": {k: v for k, v in links.items() if v}})


def write(path: Path, lock: Mapping[str, Any]) -> None:
    path.write_text(json.dumps(lock, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def problems(lock: Mapping[str, Any]) -> list[str]:
    """What a reader would trip on; empty when the lock is fine."""
    if lock.get("schema") != SCHEMA:
        return [f"schema is {lock.get('schema')!r}, expected {SCHEMA!r}"]
    links_problems = []
    for name, url in (lock.get("links") or {}).items():
        if name not in LINKS:
            links_problems.append(f"links: unknown link {name!r}")
        elif not str(url).startswith("https://"):
            links_problems.append(f"links: {name} is not an https URL")
    found: list[str] = links_problems
    seen: set[str] = set()
    for index, video in enumerate(lock.get("videos", [])):
        where = video.get("id") or f"videos[{index}]"
        missing = [key for key in REQUIRED if key not in video]
        if missing:
            found.append(f"{where}: missing {', '.join(missing)}")
            continue
        if video["id"] in seen:
            found.append(f"{where}: listed twice")
        seen.add(video["id"])
        if video["subject"].get("kind") not in SUBJECTS:
            found.append(f"{where}: subject.kind {video['subject'].get('kind')!r} is not one of {', '.join(SUBJECTS)}")
        for name, url in video["files"].items():
            if name not in FILES:
                found.append(f"{where}: unknown file {name!r}")
            elif not str(url).startswith("https://"):
                found.append(f"{where}: {name} is not an https URL")
            elif name not in video["sha256"]:
                found.append(f"{where}: {name} has no sha256")
        if "mp4" not in video["files"] and "mp3" not in video["files"]:
            found.append(f"{where}: neither an mp4 nor an mp3")
    return found
