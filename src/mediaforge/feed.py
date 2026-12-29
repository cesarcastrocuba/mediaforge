"""``mediaforge feed``: is the podcast feed ready for Spotify and Apple Podcasts? (MF-DEC-018)

Neither Spotify nor Apple Podcasts takes episodes by upload from creators: each reads the feed that
``publish`` writes (MF-DEC-011). Once the feed is registered, every episode added to it reaches them
on its own. This command checks the feed against what they ask for, so the one registration
succeeds and later episodes are not refused, and says the feed's public address to register.

Offline it reads the feed in the source repository: the elements Spotify's Podcast Delivery
Specification (v1.10) makes mandatory (``title``, ``link``, ``description``, ``itunes:author``, a
cover, at least one episode with ``guid``, ``pubDate``, a title and an ``enclosure``) and those
Apple Podcasts asks for (``itunes:category``, ``itunes:explicit``, a language), plus the owner's
email, where Spotify sends the code that proves the show is yours. With ``--online`` it also fetches
the feed at its public address (it must match the local one, so it was pushed), the cover (a square
PNG or JPEG of 1400 to 3000 pixels) and the start of the newest episode's audio.
"""

from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from email.utils import parsedate_to_datetime
from pathlib import Path

from coreforge.result import Result, Severity

from . import media, pipeline
from . import source as sources
from .compose import book_of
from .config import Settings
from .net import Http, send

PRODUCT = "mediaforge"
ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"
COVER_MIN, COVER_MAX = 1400, 3000  # Apple Podcasts; Spotify asks only for a square
Finding = tuple[Severity, str, str]  # severity, code, message


def public_url(repository: str, settings: Settings, language: str) -> str:
    """``publish.podcast_feed_url``, else the committed feed as GitHub serves it from the source
    repository's default branch."""
    pub = settings.publish
    if pub.podcast_feed_url:
        return pub.podcast_feed_url.format(language=language)
    if not repository:
        return ""
    return f"https://raw.githubusercontent.com/{repository}/HEAD/{pub.podcast_feed.format(language=language)}"


def _text(element: ET.Element | None, path: str) -> str:
    found = element.find(path) if element is not None else None
    return (found.text or "").strip() if found is not None else ""


def cover_of(channel: ET.Element) -> str:
    image = channel.find(f"{ITUNES}image")
    if image is not None and image.get("href"):
        return str(image.get("href"))
    return _text(channel, "image/url")


def check(text: str) -> list[Finding]:
    """What Spotify or Apple Podcasts would refuse (errors) or should have (warnings)."""
    error, warning = Severity.ERROR, Severity.WARNING
    try:
        rss = ET.fromstring(text)
    except ET.ParseError as exc:
        return [(error, "feed-not-xml", f"the feed is not valid XML: {exc}")]
    channel = rss.find("channel")
    if rss.tag != "rss" or rss.get("version") != "2.0" or channel is None:
        return [(error, "feed-not-rss", "the feed is not RSS 2.0 with a channel")]
    found: list[Finding] = []
    for tag, hint in (("title", "the source's title"), ("link", "the source's site"), ("description", "its summary")):
        if not _text(channel, tag):
            found.append((error, f"feed-no-{tag}", f"the feed has no {tag} ({hint} in mediaforge.yaml or book.yaml)"))
    if not _text(channel, f"{ITUNES}author"):
        found.append((error, "feed-no-author", "Spotify requires itunes:author: set publish.author"))
    if not _text(channel, f"{ITUNES}owner/{ITUNES}email"):
        found.append(
            (error, "feed-no-email", "no itunes:owner email: set publish.owner_email (Spotify sends its code there)")
        )
    cover = cover_of(channel)
    if not cover:
        found.append((error, "feed-no-cover", "no cover: set publish.podcast_cover or publish.podcast_image"))
    elif not cover.startswith("https://"):
        found.append((error, "feed-cover-not-https", f"the cover is not an https address: {cover}"))
    if channel.find(f"{ITUNES}category") is None:
        found.append((warning, "feed-no-category", "Apple Podcasts asks for itunes:category: publish.podcast_category"))
    if not _text(channel, "language"):
        found.append((warning, "feed-no-language", "the feed names no language"))
    show = _text(channel, "title")
    if channel.find(f"{ITUNES}type") is None:
        found.append((warning, "feed-no-type", "no itunes:type: publish.podcast_type (serial or episodic)"))
    items = channel.findall("item")
    if not items:
        found.append((error, "feed-no-episode", "no episode yet: publish a video with its MP3 first"))
    guids: set[str] = set()
    for index, item in enumerate(items, start=1):
        where = _text(item, "title") or f"episode {index}"
        if not _text(item, "title"):
            found.append((error, "episode-no-title", f"{where}: no title"))
        elif show and re.search(rf"\b{re.escape(show)}\b", where, flags=re.IGNORECASE):
            found.append(
                (
                    warning,
                    "episode-title-show",
                    f"{where}: Apple asks not to repeat the show's name in an episode title",
                )
            )
        guid = _text(item, "guid")
        if not guid:
            found.append((error, "episode-no-guid", f"{where}: no guid"))
        elif guid in guids:
            found.append((error, "episode-guid-twice", f"{where}: guid {guid} is used twice"))
        guids.add(guid)
        try:
            parsedate_to_datetime(_text(item, "pubDate"))
        except TypeError, ValueError:
            found.append((error, "episode-no-date", f"{where}: pubDate is missing or not RFC 2822"))
        enclosure = item.find("enclosure")
        url = enclosure.get("url", "") if enclosure is not None else ""
        if enclosure is None or not url.startswith("https://"):
            found.append((error, "episode-no-audio", f"{where}: no https enclosure"))
            continue
        if enclosure.get("type") != "audio/mpeg":
            found.append(
                (error, "episode-not-mp3", f"{where}: the enclosure is {enclosure.get('type')}, not audio/mpeg")
            )
        if not enclosure.get("length", "0").isdigit() or int(enclosure.get("length", "0")) <= 0:
            found.append((warning, "episode-no-length", f"{where}: the enclosure gives no length in bytes"))
    return found


def check_online(text: str, url: str, run: Http) -> list[Finding]:
    """The feed at ``url`` is the local one, its cover is a fitting image and the audio answers."""
    error, warning = Severity.ERROR, Severity.WARNING
    found: list[Finding] = []
    answer = run("GET", url, {}, None)
    if answer.status != 200:
        found.append(
            (error, "feed-not-online", f"{url} answers {answer.status or 'nothing'}: commit and push the feed")
        )
    elif answer.body.decode("utf-8", "replace").strip() != text.strip():
        found.append((warning, "feed-not-pushed", f"{url} differs from the local feed: commit and push it"))
    channel = ET.fromstring(text).find("channel")
    assert channel is not None  # check() passed
    cover = cover_of(channel)
    if cover:
        image = run("GET", cover, {}, None)
        if image.status != 200:
            found.append(
                (error, "cover-not-online", f"{cover} answers {image.status or 'nothing'}: commit and push it")
            )
        else:
            found += _cover(image.body, cover)
    items = channel.findall("item")
    enclosure = items[0].find("enclosure") if items else None
    if enclosure is not None and enclosure.get("url"):
        audio = run("GET", str(enclosure.get("url")), {"Range": "bytes=0-1"}, None)
        if audio.status not in (200, 206):
            found.append((error, "audio-not-online", f"{enclosure.get('url')} answers {audio.status or 'nothing'}"))
        elif audio.status == 200:
            found.append((warning, "audio-no-ranges", "the audio host ignores byte ranges, which podcast apps use"))
    return found


def _cover(data: bytes, url: str) -> list[Finding]:
    from PIL import Image  # designforge[images]

    try:
        with Image.open(io.BytesIO(data)) as image:
            width, height, kind, mode = image.width, image.height, image.format, image.mode
    except OSError:
        return [(Severity.ERROR, "cover-not-image", f"{url} is not an image")]
    found: list[Finding] = []
    if width != height:
        found.append((Severity.ERROR, "cover-not-square", f"the cover is {width} x {height}; it must be square"))
    if not COVER_MIN <= width <= COVER_MAX:
        found.append(
            (Severity.WARNING, "cover-size", f"the cover is {width} px wide; Apple asks for {COVER_MIN} to {COVER_MAX}")
        )
    if kind not in ("PNG", "JPEG"):
        found.append((Severity.ERROR, "cover-format", f"the cover is {kind}; use PNG or JPEG"))
    if mode not in ("RGB", "P", "L"):
        found.append(
            (Severity.WARNING, "cover-colour", f"the cover is in {mode}; Apple asks for RGB without transparency")
        )
    return found


def feed_command(
    books: Sequence[str],
    settings: Settings,
    *,
    root: Path = Path("."),
    online: bool = False,
    write: bool = False,
    run: Http = send,
) -> Result:
    result = Result(command="feed", product=PRODUCT)
    pub = settings.publish
    for book_name in books:
        repo = pipeline.find_book(book_name, settings, root)
        if write:
            from .publish import write_feeds  # publish imports this module

            for written in write_feeds(repo, settings):
                result.artifacts.append(str(written))
                result.add("feed-written", f"{repo.name}: wrote {written} from {media.FILE}; commit it", Severity.INFO)
        book = book_of(sources.read(repo))
        repository = pub.repository or book.repository
        lock = media.read(repo / media.FILE)
        languages = sorted({v["language"] for v in lock.get("videos", []) if v.get("files", {}).get("mp3")})
        if not languages:
            result.add(
                "no-episodes", f"{repo.name}: no published MP3 in {media.FILE}; run mediaforge publish --yes first"
            )
            continue
        for language in languages:
            path = repo / pub.podcast_feed.format(language=language)
            if not path.is_file():
                result.add("no-feed", f"{repo.name}: {path} not found; run mediaforge publish --yes")
                continue
            text = path.read_text(encoding="utf-8")
            url = public_url(repository, settings, language)
            findings = check(text)
            if online and url and not any(severity is Severity.ERROR for severity, _, _ in findings):
                findings += check_online(text, url, run)
            for severity, code, message in findings:
                result.add(code, f"{repo.name} ({language}): {message}", severity, file=str(path))
            result.data.setdefault("feeds", []).append({"source": repo.name, "language": language, "url": url})
            if not any(severity is Severity.ERROR for severity, _, _ in findings):
                result.add(
                    "feed-ready",
                    f"{repo.name} ({language}): add {url} once in Spotify for Creators and Apple Podcasts Connect",
                    Severity.INFO,
                )
    return result
