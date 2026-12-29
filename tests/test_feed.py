"""`mediaforge feed`: the podcast feed is ready for Spotify and Apple Podcasts (MF-DEC-018)."""

from __future__ import annotations

import io
import json
from collections.abc import Mapping
from pathlib import Path

import pytest
from PIL import Image
from test_publish import NOW, FakeGh, _with
from test_validate import FakeProbe, built  # noqa: F401  (the fixture)

from mediaforge import cli, feed, publish
from mediaforge.config import Publish, Settings
from mediaforge.net import Response

REPO = Path("books") / "handbook-example-architecture"
COVER = "https://example.org/cover.png"


def _png(width: int, height: int, mode: str = "RGB") -> bytes:
    out = io.BytesIO()
    Image.new(mode, (width, height)).save(out, "PNG")
    return out.getvalue()


class FakeWeb:
    def __init__(self, pages: Mapping[str, Response]) -> None:
        self.pages = dict(pages)
        self.calls: list[tuple[str, dict[str, str]]] = []

    def __call__(self, method: str, url: str, headers: Mapping[str, str], body: bytes | None) -> Response:
        self.calls.append((url, dict(headers)))
        return self.pages.get(url, Response(404))


def _published(root: Path, **values: str) -> tuple[Settings, Path]:
    settings = _with(root, **values)
    publish.publish(["example"], settings, root=root, yes=True, run=FakeGh(), probe=FakeProbe(), now=NOW)
    return settings, root / REPO / "podcast" / "en.xml"


def test_a_complete_feed_is_ready_and_gives_its_address(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, _ = built
    settings, _ = _published(root, author="The Author", owner_email="a@example.org", podcast_image=COVER)
    result = feed.feed_command(["example"], settings, root=root)
    assert [p.code for p in result.problems] == ["feed-ready"]
    url = "https://raw.githubusercontent.com/someone/handbook-example/HEAD/podcast/en.xml"
    assert result.data["feeds"] == [{"source": "handbook-example-architecture", "language": "en", "url": url}]


def test_a_feed_without_author_or_email_is_refused(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, _ = built
    settings, _ = _published(root, podcast_image=COVER)
    codes = [p.code for p in feed.feed_command(["example"], settings, root=root).problems]
    assert "feed-no-author" in codes and "feed-no-email" in codes and "feed-ready" not in codes


def test_nothing_published_yet(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, _ = built
    assert [p.code for p in feed.feed_command(["example"], _with(root), root=root).problems] == ["no-episodes"]


def test_episode_rules() -> None:
    text = (
        '<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd"><channel>'
        "<title>T</title><link>https://s</link><description>D</description><language>en</language>"
        "<itunes:author>A</itunes:author><itunes:owner><itunes:email>e@x</itunes:email></itunes:owner>"
        '<itunes:image href="http://insecure/c.png"/><itunes:category text="Technology"/>'
        '<item><title>One</title><guid>g</guid><pubDate>yesterday</pubDate><enclosure url="https://a/1.m4a" type="audio/mp4" length="0"/></item>'
        "<item><title>Two</title><guid>g</guid><pubDate>Sun, 20 Dec 2026 10:00:00 +0000</pubDate></item>"
        "</channel></rss>"
    )
    codes = [code for _, code, _ in feed.check(text)]
    assert codes == [
        "feed-cover-not-https",
        "feed-no-type",
        "episode-no-date",
        "episode-not-mp3",
        "episode-no-length",
        "episode-guid-twice",
        "episode-no-audio",
    ]
    assert [code for _, code, _ in feed.check("<rss")] == ["feed-not-xml"]


def test_online_checks_the_pushed_feed_cover_and_audio(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, _ = built
    settings, path = _published(root, author="A", owner_email="a@example.org", podcast_image=COVER)
    text = path.read_text()
    url = feed.public_url("someone/handbook-example", settings, "en")
    mp3 = "https://github.com/someone/handbook-example/releases/download/v6.1.4/en-overview.mp3"
    web = FakeWeb(
        {url: Response(200, text.encode()), COVER: Response(200, _png(1400, 1400)), mp3: Response(206, b"ID")}
    )
    result = feed.feed_command(["example"], settings, root=root, online=True, run=web)
    assert [p.code for p in result.problems] == ["feed-ready"]
    assert (mp3, {"Range": "bytes=0-1"}) in web.calls
    web.pages[url] = Response(200, b"<rss/>")
    web.pages[COVER] = Response(200, _png(1000, 800, "RGBA"))
    web.pages[mp3] = Response(200, b"ID3")
    codes = [p.code for p in feed.feed_command(["example"], settings, root=root, online=True, run=web).problems]
    assert codes == ["feed-not-pushed", "cover-not-square", "cover-size", "cover-colour", "audio-no-ranges"]


def test_the_address_can_be_set() -> None:
    settings = Settings(publish=Publish(podcast_feed_url="https://site.example/podcast/{language}.xml"))
    assert feed.public_url("x/y", settings, "es") == "https://site.example/podcast/es.xml"


def test_cli(built: tuple[Path, Path], capsys: pytest.CaptureFixture[str]) -> None:  # noqa: F811
    root, _ = built
    code = cli.main(["feed", str(root / REPO), "--json"])
    report = json.loads(capsys.readouterr().out)
    assert report["command"] == "feed" and code == 1
    assert [p["code"] for p in report["problems"]] == ["no-episodes"]


def test_write_rebuilds_the_feed_from_the_lock(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, _ = built
    settings, path = _published(root, author="The Author", owner_email="a@example.org", podcast_image=COVER)
    path.write_text("stale", encoding="utf-8")
    result = feed.feed_command(["example"], settings, root=root, write=True)
    codes = [p.code for p in result.problems]
    assert codes[0] == "feed-written" and "feed-ready" in codes
    assert "<itunes:type>serial</itunes:type>" in path.read_text(encoding="utf-8")
