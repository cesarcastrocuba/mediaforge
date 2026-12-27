"""`mediaforge youtube`: a published video to the user's channel (MF-DEC-017), against a fake Google."""

from __future__ import annotations

import json
import socket
from collections.abc import Mapping
from pathlib import Path

import pytest
from test_publish import NOW, FakeGh, _with
from test_validate import FakeProbe, built  # noqa: F401  (the fixture)

from mediaforge import cli, media, publish, youtube
from mediaforge.config import Publish, Settings

REPO = Path("books") / "handbook-example-architecture"


class FakeGoogle:
    """Answers like the YouTube Data API; ``fail`` names a path part that answers 403."""

    def __init__(self, fail: str = "", channel: str = "UCmine", break_once: bool = False) -> None:
        self.calls: list[tuple[str, str, dict[str, str], bytes | None]] = []
        self.fail = fail
        self.channel = channel
        self.break_once = break_once

    def __call__(self, method: str, url: str, headers: Mapping[str, str], body: bytes | None) -> youtube.Response:
        self.calls.append((method, url, dict(headers), body))
        if self.fail and self.fail in url:
            return youtube.Response(403, json.dumps({"error": {"message": f"{self.fail} forbidden"}}).encode())
        if url.endswith("/token"):
            return youtube.Response(200, json.dumps({"access_token": "fresh", "refresh_token": "kept"}).encode())
        if "/channels" in url:
            return youtube.Response(200, json.dumps({"items": [{"id": self.channel}]}).encode())
        if "uploadType=resumable" in url:
            return youtube.Response(200, b"", {"location": "https://upload.example/session"})
        if url == "https://upload.example/session":
            if headers.get("Content-Range", "").startswith("bytes */"):
                return youtube.Response(308, b"", {"range": "bytes=0-2"})
            if self.break_once:
                self.break_once = False
                return youtube.Response(503, b"")
            return youtube.Response(200, json.dumps({"id": "abc123"}).encode())
        return youtube.Response(200, b"{}")


def _published(root: Path, **values: str) -> Settings:
    settings = _with(root, **values)
    result = publish.publish(["example"], settings, root=root, yes=True, run=FakeGh(), probe=FakeProbe(), now=NOW)
    assert "published" in [p.code for p in result.problems]
    return settings


def test_without_yes_nothing_is_uploaded(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, _ = built
    settings = _published(root)
    google = FakeGoogle()
    result = youtube.youtube(["example"], settings, root=root, run=google, token=lambda: "t")
    dry = [p for p in result.problems if p.code == "dry-run"]
    assert dry and "as private with captions.vtt, poster.jpg" in dry[0].message
    assert google.calls == []


def test_a_video_not_yet_published_is_refused(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, _ = built
    result = youtube.youtube(["example"], _with(root), root=root, yes=True, run=FakeGoogle(), token=lambda: "t")
    assert [p.code for p in result.problems] == ["not-published"]


def test_upload_private_with_captions_thumbnail_and_playlist(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, out = built
    settings = _published(root, youtube_channel="UCmine")
    google = FakeGoogle()
    result = youtube.youtube(["example"], settings, root=root, yes=True, playlist="PL1", run=google, token=lambda: "t")
    assert [p.code for p in result.problems] == ["uploaded"]
    start = next(c for c in google.calls if "uploadType=resumable" in c[1])
    meta = json.loads(start[3] or b"")
    assert meta["status"] == {
        "privacyStatus": "private",
        "selfDeclaredMadeForKids": False,
        "containsSyntheticMedia": False,
    }
    assert meta["snippet"]["description"] == (out / "youtube.txt").read_text()
    assert meta["snippet"]["defaultAudioLanguage"] == "en" and meta["snippet"]["categoryId"] == "27"
    assert start[2]["X-Upload-Content-Length"] == str((out / "video.mp4").stat().st_size)
    urls = [c[1] for c in google.calls]
    assert any("/captions?" in u for u in urls) and any("/thumbnails/set?" in u for u in urls)
    assert any("/playlistItems?" in u for u in urls)
    lock = media.read(root / REPO / media.FILE)
    assert lock["videos"][0]["youtube"] == "https://www.youtube.com/watch?v=abc123"
    assert media.problems(lock) == []
    again = youtube.youtube(["example"], settings, root=root, yes=True, run=google, token=lambda: "t")
    assert [p.code for p in again.problems] == ["already-on-youtube"]


def test_a_broken_transfer_resumes() -> None:
    google = FakeGoogle(break_once=True)
    assert youtube.upload_video("t", b"0123456789", {"snippet": {}}, google) == "abc123"
    puts = [c for c in google.calls if c[0] == "PUT"]
    assert puts[1][2]["Content-Range"] == "bytes */10"
    assert puts[-1][2]["Content-Range"] == "bytes 3-9/10" and puts[-1][3] == b"3456789"


def test_another_channel_is_refused(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, _ = built
    google = FakeGoogle(channel="UCother")
    settings = _published(root, youtube_channel="UCmine")
    result = youtube.youtube(["example"], settings, root=root, yes=True, run=google, token=lambda: "t")
    assert [p.code for p in result.problems] == ["wrong-channel"]
    assert not any("uploadType=resumable" in c[1] for c in google.calls)


def test_a_refused_thumbnail_is_a_warning(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, _ = built
    google = FakeGoogle(fail="thumbnails")
    result = youtube.youtube(["example"], _published(root), root=root, yes=True, run=google, token=lambda: "t")
    codes = {p.code: p for p in result.problems}
    assert "uploaded" in codes and codes["thumbnail-failed"].severity.value == "warning"
    assert "verified channel" in codes["thumbnail-failed"].message


def test_a_changed_video_is_not_uploaded(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, out = built
    settings = _published(root)
    (out / "video.mp4").write_bytes(b"something else")
    result = youtube.youtube(["example"], settings, root=root, yes=True, run=FakeGoogle(), token=lambda: "t")
    assert [p.code for p in result.problems] == ["not-the-published-file"]


def test_titles_and_descriptions_fit_youtube() -> None:
    assert youtube.title_of("A <b> title " + "x" * 200).startswith("A ‹b› title")
    assert len(youtube.title_of("x" * 200)) == youtube.TITLE_MAX
    assert len(youtube.description_of("é" * 4000).encode()) <= youtube.DESCRIPTION_MAX


def _client(tmp_path: Path) -> Path:
    path = tmp_path / "client.json"
    path.write_text(json.dumps({"installed": {"client_id": "cid", "client_secret": "sec"}}))
    return path


def test_sign_in_once_then_refresh(tmp_path: Path) -> None:
    settings = Settings(publish=Publish(youtube_client=str(_client(tmp_path)), youtube_token=str(tmp_path / "t.json")))
    google = FakeGoogle()
    opened: list[str] = []

    def listen(server: socket.socket, state: str) -> str:
        assert f"state={state}" in opened[0] and "code_challenge_method=S256" in opened[0]
        return "the-code"

    assert youtube.access_token(settings, google, browser=opened.append, listen=listen) == "fresh"
    exchange = google.calls[-1][3] or b""
    assert b"grant_type=authorization_code" in exchange and b"code_verifier=" in exchange
    assert json.loads((tmp_path / "t.json").read_text()) == {"client_id": "cid", "refresh_token": "kept"}
    google.calls.clear()
    assert youtube.access_token(settings, google, browser=opened.append, listen=listen) == "fresh"
    assert len(opened) == 1 and b"grant_type=refresh_token" in (google.calls[0][3] or b"")


def test_the_token_lives_in_the_user_folder(tmp_path: Path) -> None:
    path = youtube.token_path(Settings(), {"XDG_CONFIG_HOME": str(tmp_path)})
    assert path == tmp_path / "mediaforge" / "youtube-token.json"


def test_no_client_is_explained() -> None:
    with pytest.raises(youtube.YouTubeError, match="publish.youtube_client"):
        youtube.read_client("")


def test_cli_dry_run(built: tuple[Path, Path], capsys: pytest.CaptureFixture[str]) -> None:  # noqa: F811
    root, _ = built
    code = cli.main(["youtube", str(root / REPO), "--root", str(root), "--json"])
    report = json.loads(capsys.readouterr().out)
    assert report["command"] == "youtube" and code == 1
    assert [p["code"] for p in report["problems"]] == ["not-published"]


def test_pending_lists_videos_not_on_youtube_overview_first() -> None:
    lock = {
        "videos": [
            {"id": "en/ch02", "files": {"mp4": "https://x/2.mp4"}},
            {"id": "en/ch01", "files": {"mp4": "https://x/1.mp4"}, "youtube": "https://www.youtube.com/watch?v=a"},
            {"id": "en/overview", "files": {"mp4": "https://x/o.mp4"}},
            {"id": "en/ch03", "files": {"mp3": "https://x/3.mp3"}},
        ]
    }
    assert youtube.pending(lock) == ["overview", "ch02"]


def test_all_uploads_what_is_pending_within_the_limit(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, _ = built
    settings = _published(root)
    google = FakeGoogle()
    none = youtube.youtube(
        ["example"], settings, root=root, video_dir="all", yes=True, limit=0, run=google, token=lambda: "t"
    )
    assert [p.code for p in none.problems] == ["uploaded"]
    again = youtube.youtube(["example"], settings, root=root, video_dir="all", yes=True, run=google, token=lambda: "t")
    assert [p.code for p in again.problems] == ["nothing-to-upload"]


def test_the_limit_stops_a_run(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, _ = built
    settings = _published(root)
    result = youtube.youtube(["example", "example"], settings, root=root, video_dir="all", limit=1, run=FakeGoogle())
    assert [p.code for p in result.problems] == ["dry-run", "limit"]


def test_a_spent_quota_stops_the_run(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, _ = built
    settings = _published(root)

    def spent(method: str, url: str, headers: Mapping[str, str], body: bytes | None) -> youtube.Response:
        return youtube.Response(
            403,
            json.dumps(
                {"error": {"message": "The request cannot be completed because you have exceeded your quota."}}
            ).encode(),
        )

    result = youtube.youtube(
        ["example", "example"], settings, root=root, video_dir="all", yes=True, run=spent, token=lambda: "t"
    )
    assert [p.code for p in result.problems] == ["youtube-failed", "quota"]


def test_the_channel_upload_limit_stops_the_run(built: tuple[Path, Path]) -> None:  # noqa: F811
    root, _ = built
    settings = _published(root)
    message = "The user has exceeded the number of videos they may upload."

    def capped(method: str, url: str, headers: Mapping[str, str], body: bytes | None) -> youtube.Response:
        return youtube.Response(400, json.dumps({"error": {"message": message}}).encode())

    result = youtube.youtube(
        ["example", "example"], settings, root=root, video_dir="all", yes=True, run=capped, token=lambda: "t"
    )
    assert [p.code for p in result.problems] == ["youtube-failed", "upload-limit"]
