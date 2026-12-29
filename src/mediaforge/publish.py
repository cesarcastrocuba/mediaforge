"""``mediaforge publish``: a validated video to its book's GitHub release (MF-DEC-008), its entry in
the book's ``media.lock.json`` (MF-DEC-012), the podcast feed (MF-DEC-011) and a YouTube
description to paste.

The upload uses the GitHub CLI (``gh``) signed in as the person publishing: it is public and cannot
be taken back once people download it, so it only runs with ``--yes``; without it, ``publish``
says what it would do. The book repository's files (``media.lock.json``, the feed) are written in
the working tree for a person to commit.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from email.utils import format_datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from coreforge.result import Result, Severity

from . import media, pipeline
from . import source as sources
from .compose import Book, book_of, chapter_heading
from .config import Settings
from .feed import public_url
from .validate import Probe, validate

PRODUCT = "mediaforge"
ASSETS = {"mp4": "video.mp4", "poster": "poster.jpg", "vtt": "captions.vtt", "mp3": "narration.mp3"}
SUFFIX = {"mp4": ".mp4", "poster": ".jpg", "vtt": ".vtt", "mp3": ".mp3"}
ITUNES = "http://www.itunes.com/dtds/podcast-1.0.dtd"
CHAPTER_MIN = 10.0  # YouTube ignores chapters when one is shorter than 10 seconds
CHAPTERS_MIN = 3  # ... or when there are fewer than three

Gh = Callable[[Sequence[str]], tuple[int, str]]  # gh arguments -> exit code, standard output


def gh(args: Sequence[str]) -> tuple[int, str]:
    found = shutil.which("gh")
    if not found:
        return 127, "gh not found: install the GitHub CLI and run gh auth login"
    done = subprocess.run([found, *args], capture_output=True, text=True, check=False)
    return done.returncode, done.stdout if done.returncode == 0 else done.stderr


def asset_name(item: pipeline.Video, key: str) -> str:
    """``en-overview.mp4``: unique per video within the release."""
    language = item.meta.get("language", "en")
    return f"{language}-{item.folder.replace('/', '-')}{SUFFIX[key]}"


def release_tag(repository: str, wanted: str, run: Gh) -> str:
    if wanted != "latest":
        return wanted
    code, out = run(["release", "view", "--repo", repository, "--json", "tagName"])
    if code:
        raise RuntimeError(f"no release in {repository}: {out.strip()}")
    return str(json.loads(out)["tagName"])


def _clock(seconds: float) -> str:
    whole = int(seconds)
    hours, rest = divmod(whole, 3600)
    return f"{hours}:{rest // 60:02d}:{rest % 60:02d}" if hours else f"{rest // 60}:{rest % 60:02d}"


def youtube_chapters(
    timings: dict[str, Any], intro: float, outro: float = 0.0, first: str = "Introduction"
) -> list[str]:
    """``0:00 Introduction`` lines from the script's scenes, as YouTube reads them from a description.

    Times are on the video's clock (the narration starts after ``intro``). The first chapter starts
    at 0:00 and is called ``first`` (``publish.youtube_intro``). Every chapter lasts YouTube's 10 seconds at least: a chapter
    that would follow the one before too soon starts a moment into its scene, and a scene too short
    for that stays in the chapter before. Fewer than three chapters gives none, as YouTube would ignore them.
    """
    scenes = timings.get("scenes", [])
    if not scenes or not all(scene.get("title") for scene in scenes):
        return []
    end = float(timings.get("seconds", scenes[-1]["end"])) + intro + outro
    starts = [float(scene["start"]) + intro for scene in scenes]
    kept = [(0.0, first)]
    for index, scene in enumerate(scenes[1:], start=1):
        following = starts[index + 1] if index + 1 < len(scenes) else end
        at = float(math.ceil(max(starts[index], kept[-1][0] + CHAPTER_MIN)))
        if at < following:  # else the scene is too short for a chapter and stays in the one before
            kept.append((at, str(scene["title"])))
    if len(kept) > 1 and end - kept[-1][0] < CHAPTER_MIN:
        kept.pop()  # a short last scene, such as the closing, joins the chapter before
    if len(kept) < CHAPTERS_MIN:
        return []
    return [f"{_clock(start)} {title}" for start, title in kept]


def youtube_description(
    item: pipeline.Video, book: Book, settings: Settings, links: dict[str, str], chapters: Sequence[str] = ()
) -> str:
    lines = [item.title, "", book.summary, "", f"Read the book: {book.site}"]
    if links.get("mp3"):
        lines.append(f"Listen (MP3): {links['mp3']}")
    if chapters:
        lines += ["", "Chapters", *chapters]
    lines += ["", settings.publish.disclosure, ""]
    return "\n".join(lines)


def cover_url(book: Book, settings: Settings, repository: str = "") -> str:
    """Where podcast apps fetch the cover: ``publish.podcast_image``, else the drawn cover as GitHub
    serves it from the source repository's default branch (``HEAD``) once it is committed."""
    pub = settings.publish
    if pub.podcast_image:
        return pub.podcast_image
    repository = repository or pub.repository or book.repository
    if not repository or not pub.podcast_cover:
        return ""
    return f"https://raw.githubusercontent.com/{repository}/HEAD/{pub.podcast_cover}"


def draw_cover(path: Path, book: Book, settings: Settings) -> Path:
    """The podcast's 3000 px square cover, drawn by DesignForge from the brand's theme: the series
    above the book's title, ``publish.podcast_subtitle`` under it and ``publish.author`` at the foot."""
    from designforge.social import write_podcast_cover

    path.parent.mkdir(parents=True, exist_ok=True)
    return write_podcast_cover(
        path,
        book.title,
        kicker=settings.brand.series,
        subtitle=settings.publish.podcast_subtitle,
        author=settings.publish.author,
        theme=settings.brand.theme,
    )


NUMBERED = re.compile(r"^(?:chapter\s+)?(\d+)[.:]?\s+(.+)$", re.IGNORECASE)


def heading_of(repo: Path, video: dict[str, Any]) -> str:
    """The heading of a video's subject: its file's front-matter ``title`` or first ``# `` line."""
    source = video.get("subject", {}).get("source", "")
    path = repo / source if source else None
    if not path or not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8")
    if text.startswith("---"):
        found = re.search(r"^title:\s*[\"']?(.*?)[\"']?\s*$", text.split("---", 2)[1], flags=re.MULTILINE)
        if found:
            return found.group(1).strip()
    return chapter_heading(text)


def headings(repo: Path, lock: dict[str, Any]) -> dict[str, str]:
    """Each video's subject heading, by id, for :func:`feed`."""
    return {video["id"]: heading_of(repo, video) for video in lock.get("videos", []) if "id" in video}


def episode(video: dict[str, Any], heading: str, book: Book, settings: Settings) -> tuple[str, str, int | None, str]:
    """An episode's title, description, number and type (MF-DEC-019).

    Apple asks for titles without the show's name or the episode number: a subject heading such as
    ``17. Code Quality`` gives number 17 (``itunes:episode``) and name ``Code Quality``. The overview
    is the show's trailer."""
    pub = settings.publish
    found = NUMBERED.match(heading.strip()) if heading else None
    number = int(found.group(1)) if found else None
    name = found.group(2).strip() if found else (heading.strip() or str(video.get("title", "")))
    fields = {
        "name": name,
        "number": "" if number is None else str(number),
        "title": str(video.get("title", "")),
        "book": book.title,
        "site": book.site,
        "summary": book.summary,
        "disclosure": pub.disclosure,
    }
    if video.get("subject", {}).get("kind") == "overview":
        return pub.trailer_title.format(**fields), pub.trailer_description.format(**fields), None, "trailer"
    return pub.episode_title.format(**fields), pub.episode_description.format(**fields), number, "full"


def feed(
    lock: dict[str, Any],
    book: Book,
    settings: Settings,
    language: str,
    now: datetime | None = None,
    image: str = "",
    heads: dict[str, str] | None = None,
) -> str:
    """RSS 2.0 with the iTunes tags podcast apps ask for: one episode per video with an MP3.

    ``image`` is the cover's address (:func:`cover_url`); empty: ``publish.podcast_image``.
    ``heads`` maps a video's id to its subject's heading (:func:`headings`)."""
    pub = settings.publish
    image = image or pub.podcast_image
    now = now or datetime.now(UTC)
    heads = heads or {}
    items = []
    for video in lock.get("videos", []):
        mp3 = video.get("files", {}).get("mp3")
        if video.get("language") != language or not mp3:
            continue
        seconds = int(round(float(video.get("seconds", 0))))
        title, description, number, kind = episode(video, heads.get(video["id"], ""), book, settings)
        numbered = f"<itunes:episode>{number}</itunes:episode>" if number is not None else ""
        items.append(
            "<item>"
            f"<title>{escape(title)}</title>"
            f'<guid isPermaLink="false">{escape(book.repository or book.site)}#{escape(video["id"])}</guid>'
            f"<description>{escape(description)}</description>"
            f'<enclosure url="{escape(mp3)}" length="{int(video.get("bytes", {}).get("mp3", 0))}" type="audio/mpeg"/>'
            f"<pubDate>{format_datetime(datetime.fromisoformat(video.get('published', now.isoformat())))}</pubDate>"
            f"<itunes:duration>{seconds}</itunes:duration>"
            f"<itunes:episodeType>{kind}</itunes:episodeType>"
            f"{numbered}"
            "<itunes:explicit>false</itunes:explicit>"
            "</item>"
        )
    summary = pub.podcast_description.format(
        name=book.title,
        number="",
        title=book.title,
        book=book.title,
        site=book.site,
        summary=book.summary,
        disclosure=pub.disclosure,
    ).strip()
    channel = [
        f"<title>{escape(book.title)}</title>",
        f"<link>{escape(book.site)}</link>",
        f"<description>{escape(summary)}</description>",
        f"<language>{escape(language)}</language>",
        f"<lastBuildDate>{format_datetime(now)}</lastBuildDate>",
        f'<itunes:category text="{escape(pub.podcast_category)}"/>',
        f"<itunes:type>{escape(pub.podcast_type)}</itunes:type>",
        "<itunes:explicit>false</itunes:explicit>",
    ]
    if pub.author:
        channel.append(f"<itunes:author>{escape(pub.author)}</itunes:author>")
    if pub.owner_email:
        name = f"<itunes:name>{escape(pub.author)}</itunes:name>" if pub.author else ""
        channel.append(f"<itunes:owner>{name}<itunes:email>{escape(pub.owner_email)}</itunes:email></itunes:owner>")
    if image:
        channel.append(f'<itunes:image href="{escape(image)}"/>')
        channel.append(
            f"<image><url>{escape(image)}</url><title>{escape(book.title)}</title>"
            f"<link>{escape(book.site)}</link></image>"
        )
    body = "".join(channel) + "".join(items)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:itunes="{ITUNES}"><channel>{body}</channel></rss>\n'


def write_feeds(repo: Path, settings: Settings, now: datetime | None = None) -> list[Path]:
    """Write each language's feed again from ``media.lock.json``, as ``publish`` does, uploading
    nothing: for a change of the feed's settings or format (``mediaforge feed --write``)."""
    pub = settings.publish
    book = book_of(sources.read(repo))
    repository = pub.repository or book.repository
    lock = media.read(repo / media.FILE)
    image = cover_url(book, settings, repository)
    heads = headings(repo, lock)
    written = []
    for language in sorted({v["language"] for v in lock.get("videos", []) if v.get("files", {}).get("mp3")}):
        path = repo / pub.podcast_feed.format(language=language)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(feed(lock, book, settings, language, now, image, heads), encoding="utf-8")
        written.append(path)
    return written


def publish(
    books: Sequence[str],
    settings: Settings,
    *,
    root: Path = Path("."),
    video_dir: str = "overview",
    yes: bool = False,
    run: Gh = gh,
    probe: Probe | None = None,
    now: datetime | None = None,
) -> Result:
    result = Result(command="publish", product=PRODUCT)
    checked = validate(books, settings, root=root, video_dir=video_dir, probe=probe)
    result.extend(checked.problems)
    if not checked.ok:
        result.add("not-valid", "validate found errors: nothing was published")
        return result
    pub = settings.publish
    for book_name in books:
        item = pipeline.video(pipeline.find_book(book_name, settings, root), video_dir, settings, root)
        book = book_of(sources.read(item.repo))
        repository = pub.repository or book.repository
        if not repository:
            result.add(
                "no-repository",
                f"{item.name}: set publish.repository, or repository in mediaforge.yaml (repository.url in book.yaml)",
            )
            continue
        manifest = json.loads((item.out / "manifest.json").read_text(encoding="utf-8"))
        present = {key: item.out / file for key, file in ASSETS.items() if (item.out / file).is_file()}
        try:
            tag = release_tag(repository, pub.release, run)
        except RuntimeError as exc:
            result.add("no-release", f"{item.name}: {exc}")
            continue
        base = f"https://github.com/{repository}/releases/download/{tag}"
        links = {key: f"{base}/{asset_name(item, key)}" for key in present}
        staged = item.out / "release"
        shutil.rmtree(staged, ignore_errors=True)
        staged.mkdir()
        for key, path in present.items():
            shutil.copyfile(path, staged / asset_name(item, key))
        names = sorted(str(staged / asset_name(item, key)) for key in present)
        if not yes:
            result.add(
                "dry-run",
                f"{item.name}: would upload {len(names)} files to {repository} release {tag}; run with --yes",
                Severity.WARNING,
            )
            continue
        code, out = run(["release", "upload", tag, *names, "--repo", repository, "--clobber"])
        if code:
            result.add("upload-failed", f"{item.name}: {out.strip()}")
            continue
        timings = json.loads((item.out / "timings.json").read_text(encoding="utf-8"))
        seconds = timings["seconds"]
        entry = media.entry(
            folder=item.folder,
            meta=item.meta,
            title=item.title,
            seconds=float(seconds) + settings.output.intro + settings.output.outro,
            files=links,
            sha256={key: manifest["files"][ASSETS[key]] for key in present},
            script_commit=manifest.get("script_commit", ""),
        )
        entry["bytes"] = {key: path.stat().st_size for key, path in present.items()}
        entry["published"] = (now or datetime.now(UTC)).isoformat(timespec="seconds")
        lock_path = item.repo / media.FILE
        language = entry["language"]
        lock = media.upsert(media.read(lock_path), entry)
        feed_url = public_url(repository, settings, language)
        if feed_url and language == sources.read(item.repo).language:
            lock = media.set_links(lock, {"feed": feed_url})
        media.write(lock_path, lock)
        # The captions also go next to the script: a site shows them only from its own address,
        # since release downloads send no CORS headers (HandbookForge HF-DEC-021).
        if "vtt" in present:
            captions = item.repo / "video" / item.folder / "captions.vtt"
            captions.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(present["vtt"], captions)
            result.artifacts.append(str(captions))
        feed_path = item.repo / pub.podcast_feed.format(language=language)
        feed_path.parent.mkdir(parents=True, exist_ok=True)
        image = cover_url(book, settings, repository)
        if not pub.podcast_image and pub.podcast_cover:
            cover_path = draw_cover(item.repo / pub.podcast_cover, book, settings)
            result.artifacts.append(str(cover_path))
        feed_path.write_text(
            feed(lock, book, settings, language, now, image, headings(item.repo, lock)), encoding="utf-8"
        )
        chapters = youtube_chapters(timings, settings.output.intro, settings.output.outro, pub.youtube_intro)
        description = youtube_description(item, book, settings, links, chapters)
        (item.out / "youtube.txt").write_text(description, encoding="utf-8")
        result.artifacts += [*links.values(), str(lock_path), str(feed_path), str(item.out / "youtube.txt")]
        result.add(
            "published",
            f"{item.name}: {len(names)} files on {repository} release {tag}; commit {media.FILE}, the feed and its cover",
            Severity.INFO,
        )
        if not image or not pub.author or not pub.owner_email:
            result.add(
                "feed-incomplete",
                "set publish.author and publish.owner_email (and a cover), then check it with mediaforge feed",
                Severity.WARNING,
            )
    return result


def links_command(
    books: Sequence[str], settings: Settings, changes: dict[str, str], *, root: Path = Path(".")
) -> Result:
    """Set or remove the links of each repository's ``media.lock.json`` (``""`` removes one).

    The Spotify, Apple Podcasts and YouTube addresses exist only once the owner has registered the
    feed or made the playlist public, so they are set by hand; ``publish`` sets the feed itself.
    """
    result = Result(command="links", product=PRODUCT)
    for key, url in changes.items():
        if key not in media.LINKS or (url and not url.startswith("https://")):
            result.add("bad-link", f"{key}: give an https address, or an empty value to remove it")
    if not result.ok:
        return result
    for book_name in books:
        repo = pipeline.find_book(book_name, settings, root)
        path = repo / media.FILE
        if not path.is_file():
            result.add("no-lock", f"{repo.name}: {media.FILE} not found; run mediaforge publish --yes first")
            continue
        lock = media.set_links(media.read(path), changes)
        media.write(path, lock)
        shown = ", ".join(f"{k} {v}" for k, v in lock.get("links", {}).items()) or "none"
        result.add("links", f"{repo.name}: links now {shown}; commit {media.FILE}", Severity.INFO, file=str(path))
        result.artifacts.append(str(path))
    return result
