"""``mediaforge youtube``: a published video to the user's YouTube channel (MF-DEC-017).

The copy on YouTube is made from the files ``publish`` already put in the source repository's
release: the same ``video.mp4`` (its SHA-256 must match ``media.lock.json``), the description in
``youtube.txt`` (chapters and the AI-voice note), ``captions.vtt`` as the video's captions and
``poster.jpg`` as its thumbnail. The video's YouTube address is then written to its entry in
``media.lock.json`` for a person to commit, and a video that already has one is not uploaded again.

Videos go up as ``publish.youtube_privacy`` says, ``private`` by default, so the channel's owner
decides in YouTube Studio when each one goes public. Without ``--yes`` the command only says what it
would upload. It signs in with the user's own Google OAuth client (``publish.youtube_client``, a
"Desktop app" client of the Google Cloud project where the user enabled the YouTube Data API v3) and
keeps the refresh token in the user's configuration folder, never in a repository. Only the Python
standard library is used.
"""

from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import secrets
import socket
import sys
import urllib.parse
import webbrowser
from collections.abc import Callable, Mapping, Sequence
from functools import partial
from pathlib import Path
from typing import Any

from coreforge.result import Result, Severity

from . import media, pipeline
from .config import Settings, user_file
from .net import Http, Response, send

PRODUCT = "mediaforge"
SCOPES = (
    "https://www.googleapis.com/auth/youtube.upload",  # videos.insert, thumbnails.set
    "https://www.googleapis.com/auth/youtube.force-ssl",  # captions.insert, playlistItems.insert
)
API = "https://www.googleapis.com/youtube/v3"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3"
PRIVACY = ("private", "unlisted", "public")
TITLE_MAX = 100  # characters (videos resource, snippet.title)
DESCRIPTION_MAX = 5000  # bytes (snippet.description)
TOKEN_FILE = "youtube-token.json"


Browser = Callable[[str], object]  # opens the consent page
Listen = Callable[[socket.socket, str], str]  # the loopback socket, the expected state -> the code


class YouTubeError(RuntimeError):
    """Google answered with an error; the message is Google's own."""


def _check(answer: Response, what: str) -> Any:
    if answer.status < 300:
        return answer.json()
    try:
        error = answer.json().get("error", {})
        message = error.get("message") if isinstance(error, dict) else answer.json().get("error_description", error)
    except ValueError:
        message = answer.body[:200].decode("utf-8", "replace")
    raise YouTubeError(f"{what}: HTTP {answer.status}: {message}")


# --- Signing in -------------------------------------------------------------------------------


def token_path(settings: Settings, environ: Mapping[str, str] | None = None) -> Path:
    """``publish.youtube_token``, else ``youtube-token.json`` next to the user's ``config.toml``."""
    if settings.publish.youtube_token:
        return Path(settings.publish.youtube_token).expanduser()
    return user_file(environ).parent / TOKEN_FILE


def read_client(path: str) -> dict[str, str]:
    """The ``installed`` part of the OAuth client JSON that Google Cloud gives for a Desktop app."""
    if not path:
        raise YouTubeError("set publish.youtube_client to the OAuth client JSON of your Google Cloud project")
    file = Path(path).expanduser()
    if not file.is_file():
        raise YouTubeError(f"publish.youtube_client: {file} not found")
    data = json.loads(file.read_text(encoding="utf-8"))
    client = data.get("installed")
    if not isinstance(client, dict) or not client.get("client_id"):
        raise YouTubeError(f"{file}: not a Desktop app OAuth client (no 'installed' client_id)")
    return {
        "client_id": client["client_id"],
        "client_secret": client.get("client_secret", ""),
        "auth_uri": client.get("auth_uri", "https://accounts.google.com/o/oauth2/auth"),
        "token_uri": client.get("token_uri", "https://oauth2.googleapis.com/token"),
    }


def _form(values: Mapping[str, str]) -> bytes:
    return urllib.parse.urlencode(values).encode()


FORM = {"Content-Type": "application/x-www-form-urlencoded"}


def _listen(server: socket.socket, state: str) -> str:
    """Wait for Google's redirect to the loopback address and return its code."""
    found: dict[str, str] = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 (the standard library's name)
            query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.path).query))
            found.update(query)
            ok = query.get("state") == state and "code" in query
            self.send_response(200 if ok else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"MediaForge is signed in. You can close this tab." if ok else b"Sign-in failed.")

        def log_message(self, *args: object) -> None:
            return

    httpd = http.server.HTTPServer(("127.0.0.1", 0), Handler, bind_and_activate=False)
    httpd.socket.close()
    httpd.socket = server
    httpd.handle_request()
    if found.get("state") != state:
        raise YouTubeError("sign-in: the answer did not come from this request (state differs)")
    if "code" not in found:
        raise YouTubeError(f"sign-in refused: {found.get('error', 'no code')}")
    return found["code"]


def sign_in(client: Mapping[str, str], run: Http, browser: Browser, listen: Listen) -> dict[str, Any]:
    """The OAuth flow for installed apps: the consent page in the browser, the answer on a loopback
    port, PKCE (S256). Returns Google's token answer, with its refresh token."""
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    redirect = f"http://127.0.0.1:{server.getsockname()[1]}"
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    query = {
        "client_id": client["client_id"],
        "redirect_uri": redirect,
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "state": state,
    }
    url = f"{client['auth_uri']}?{urllib.parse.urlencode(query)}"
    print(f"Sign in to YouTube in your browser; if it does not open, visit:\n{url}", file=sys.stderr, flush=True)
    browser(url)
    try:
        code = listen(server, state)
    finally:
        server.close()
    values = {
        "code": code,
        "client_id": client["client_id"],
        "client_secret": client["client_secret"],
        "redirect_uri": redirect,
        "grant_type": "authorization_code",
        "code_verifier": verifier,
    }
    token: dict[str, Any] = _check(run("POST", client["token_uri"], FORM, _form(values)), "sign-in")
    return token


def access_token(
    settings: Settings,
    run: Http = send,
    *,
    browser: Browser = webbrowser.open,
    listen: Listen = _listen,
    environ: Mapping[str, str] | None = None,
) -> str:
    """An access token from the saved refresh token; signs in again in the browser when there is none
    or Google no longer accepts it (it lasts 7 days while the Google Cloud app is in Testing)."""
    client = read_client(settings.publish.youtube_client)
    path = token_path(settings, environ)
    if path.is_file():
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved.get("client_id") == client["client_id"] and saved.get("refresh_token"):
            values = {
                "client_id": client["client_id"],
                "client_secret": client["client_secret"],
                "refresh_token": saved["refresh_token"],
                "grant_type": "refresh_token",
            }
            answer = run("POST", client["token_uri"], FORM, _form(values))
            if answer.status < 300:
                return str(answer.json()["access_token"])
    token = sign_in(client, run, browser, listen)
    if not token.get("refresh_token"):
        raise YouTubeError("sign-in: Google returned no refresh token")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"client_id": client["client_id"], "refresh_token": token["refresh_token"]}))
    if os.name != "nt":
        path.chmod(0o600)
    return str(token["access_token"])


# --- Uploading --------------------------------------------------------------------------------


def clean(text: str) -> str:
    """YouTube refuses ``<`` and ``>`` in titles and descriptions."""
    return text.replace("<", "‹").replace(">", "›")


def title_of(text: str) -> str:
    text = " ".join(clean(text).split())
    return text if len(text) <= TITLE_MAX else text[: TITLE_MAX - 1].rstrip() + "…"


def description_of(text: str) -> str:
    data = clean(text).encode("utf-8")
    if len(data) <= DESCRIPTION_MAX:
        return clean(text)
    return data[: DESCRIPTION_MAX - 3].decode("utf-8", "ignore") + "..."


def metadata(title: str, description: str, language: str, settings: Settings, privacy: str) -> dict[str, Any]:
    pub = settings.publish
    return {
        "snippet": {
            "title": title_of(title),
            "description": description_of(description),
            "categoryId": pub.youtube_category,
            "defaultLanguage": language,
            "defaultAudioLanguage": language,
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": pub.youtube_synthetic,
        },
    }


def upload_video(token: str, video: bytes, meta: Mapping[str, Any], run: Http, attempts: int = 4) -> str:
    """A resumable upload (videos.insert); returns the video id. A broken transfer resumes where
    Google says it stopped."""
    auth = {"Authorization": f"Bearer {token}"}
    start = run(
        "POST",
        f"{UPLOAD}/videos?uploadType=resumable&part=snippet,status",
        {
            **auth,
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
            "X-Upload-Content-Length": str(len(video)),
        },
        json.dumps(meta).encode(),
    )
    _check(start, "upload")
    session = start.headers.get("location", "")
    if not session:
        raise YouTubeError("upload: Google gave no upload address")
    sent = 0
    for _ in range(attempts):
        headers = {**auth, "Content-Type": "video/mp4"}
        if sent:
            headers["Content-Range"] = f"bytes {sent}-{len(video) - 1}/{len(video)}"
        answer = run("PUT", session, headers, video[sent:])
        if answer.status < 300:
            return str(answer.json()["id"])
        if answer.status not in (308, 500, 502, 503, 504):
            _check(answer, "upload")
        probe = run("PUT", session, {**auth, "Content-Range": f"bytes */{len(video)}"}, b"")
        if probe.status < 300:
            return str(probe.json()["id"])
        received = probe.headers.get("range", "")  # "bytes=0-1234"
        sent = int(received.rsplit("-", 1)[1]) + 1 if received else 0
    raise YouTubeError("upload: the transfer kept failing; run the command again")


def _multipart(meta: Mapping[str, Any], data: bytes, kind: str) -> tuple[str, bytes]:
    boundary = secrets.token_hex(16)
    body = (
        (
            f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(meta)}\r\n"
            f"--{boundary}\r\nContent-Type: {kind}\r\n\r\n"
        ).encode()
        + data
        + f"\r\n--{boundary}--\r\n".encode()
    )
    return f"multipart/related; boundary={boundary}", body


def add_captions(token: str, video_id: str, vtt: bytes, language: str, run: Http) -> None:
    kind, body = _multipart({"snippet": {"videoId": video_id, "language": language, "name": ""}}, vtt, "text/vtt")
    answer = run(
        "POST",
        f"{UPLOAD}/captions?uploadType=multipart&part=snippet",
        {"Authorization": f"Bearer {token}", "Content-Type": kind},
        body,
    )
    _check(answer, "captions")


def set_thumbnail(token: str, video_id: str, jpeg: bytes, run: Http) -> None:
    answer = run(
        "POST",
        f"{UPLOAD}/thumbnails/set?uploadType=media&videoId={urllib.parse.quote(video_id)}",
        {"Authorization": f"Bearer {token}", "Content-Type": "image/jpeg"},
        jpeg,
    )
    _check(answer, "thumbnail")


def add_to_playlist(token: str, video_id: str, playlist: str, run: Http) -> None:
    body = {"snippet": {"playlistId": playlist, "resourceId": {"kind": "youtube#video", "videoId": video_id}}}
    answer = run(
        "POST",
        f"{API}/playlistItems?part=snippet",
        {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
        json.dumps(body).encode(),
    )
    _check(answer, "playlist")


def my_channel(token: str, run: Http) -> str:
    answer = _check(
        run("GET", f"{API}/channels?part=id&mine=true", {"Authorization": f"Bearer {token}"}, None), "channel"
    )
    items = answer.get("items", [])
    return str(items[0]["id"]) if items else ""


def watch_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


# --- The command ------------------------------------------------------------------------------

ALL = "all"
# A full upload costs 501 of the 10,000 daily units (captions 400, thumbnail 50, playlist item 50,
# channel check 1; videos.insert has its own bucket of 100 a day), so 19 fit in one day.
DAILY = 19


def pending(lock: Mapping[str, Any]) -> list[str]:
    """The folders of the lock's published videos that have no YouTube address, overview first."""
    folders = [
        str(video["id"]).split("/", 1)[1]
        for video in lock.get("videos", [])
        if not video.get("youtube") and video.get("files", {}).get("mp4") and "/" in str(video.get("id"))
    ]
    return sorted(folders, key=lambda folder: (folder != "overview", folder))


def youtube(
    books: Sequence[str],
    settings: Settings,
    *,
    root: Path = Path("."),
    video_dir: str = "overview",
    yes: bool = False,
    privacy: str = "",
    playlist: str = "",
    limit: int = 0,
    run: Http = send,
    token: Callable[[], str] | None = None,
) -> Result:
    """Upload ``video_dir`` of each source, or with ``all`` every published video not yet on
    YouTube, at most ``limit`` (0: no limit) in one run."""
    result = Result(command="youtube", product=PRODUCT)
    pub = settings.publish
    privacy = privacy or pub.youtube_privacy
    if privacy not in PRIVACY:
        result.add("bad-privacy", f"privacy {privacy!r} is not one of {', '.join(PRIVACY)}")
        return result
    playlist = playlist or pub.youtube_playlist
    access = ""
    work: list[tuple[Path, str]] = []
    for book_name in books:
        repo = pipeline.find_book(book_name, settings, root)
        folders = pending(media.read(repo / media.FILE)) if video_dir == ALL else [video_dir]
        work += [(repo, folder) for folder in folders]
    if video_dir == ALL and not work:
        result.add("nothing-to-upload", "every published video is already on YouTube", Severity.INFO)
    done = 0
    for repo, folder in work:
        if limit and done >= limit:
            left = len(work) - done
            result.add("limit", f"stopped after {limit} videos; {left} left for another run", Severity.INFO)
            break
        item = pipeline.video(repo, folder, settings, root)
        language = item.meta.get("language", "en")
        video_id = f"{language}/{item.folder}"
        lock_path = item.repo / media.FILE
        lock = media.read(lock_path)
        entry = next((v for v in lock.get("videos", []) if v.get("id") == video_id), None)
        if entry is None:
            result.add(
                "not-published", f"{item.name}: {video_id} is not in {media.FILE}; run mediaforge publish --yes first"
            )
            continue
        if entry.get("youtube"):
            result.add("already-on-youtube", f"{item.name}: {video_id} is already at {entry['youtube']}", Severity.INFO)
            continue
        files = {name: item.out / name for name in ("video.mp4", "youtube.txt", "captions.vtt", "poster.jpg")}
        missing = [name for name in ("video.mp4", "youtube.txt") if not files[name].is_file()]
        if missing:
            result.add("missing", f"{item.name}: {', '.join(missing)} not found in {item.out}")
            continue
        video = files["video.mp4"].read_bytes()
        if hashlib.sha256(video).hexdigest() != entry.get("sha256", {}).get("mp4"):
            result.add(
                "not-the-published-file", f"{item.name}: video.mp4 differs from the published one ({media.FILE})"
            )
            continue
        extras = [name for name in ("captions.vtt", "poster.jpg") if files[name].is_file()]
        plan = f"{item.name}: would upload {video_id} as {privacy}" + (f" with {', '.join(extras)}" if extras else "")
        if playlist:
            plan += f" to playlist {playlist}"
        done += 1
        if not yes:
            result.add("dry-run", plan + "; run with --yes", Severity.WARNING)
            continue
        try:
            access = access or (token() if token else access_token(settings, run))
            if pub.youtube_channel:
                channel = my_channel(access, run)
                if channel != pub.youtube_channel:
                    result.add(
                        "wrong-channel",
                        f"signed in to channel {channel or '(none)'}, publish.youtube_channel is {pub.youtube_channel}",
                    )
                    return result
            meta = metadata(item.title, files["youtube.txt"].read_text(encoding="utf-8"), language, settings, privacy)
            uploaded = upload_video(access, video, meta, run)
        except YouTubeError as exc:
            result.add("youtube-failed", f"{item.name}: {exc}")
            if "quota" in str(exc).lower():
                result.add("quota", "YouTube's daily quota is spent: run again tomorrow", Severity.ERROR)
                return result
            if "number of videos they may upload" in str(exc):
                result.add(
                    "upload-limit", "the channel's daily upload limit is reached: run again tomorrow", Severity.ERROR
                )
                return result
            continue
        url = watch_url(uploaded)
        media.write(lock_path, media.upsert(lock, {**entry, "youtube": url}))
        result.artifacts += [url, str(lock_path)]
        result.add(
            "uploaded",
            f"{item.name}: {video_id} is on YouTube ({privacy}) at {url}; commit {media.FILE}",
            Severity.INFO,
        )
        steps: list[tuple[str, Callable[[], None]]] = []
        if files["captions.vtt"].is_file():
            vtt = files["captions.vtt"].read_bytes()
            steps.append(("captions", partial(add_captions, access, uploaded, vtt, language, run)))
        if files["poster.jpg"].is_file():
            jpeg = files["poster.jpg"].read_bytes()
            steps.append(("thumbnail", partial(set_thumbnail, access, uploaded, jpeg, run)))
        if playlist:
            steps.append(("playlist", partial(add_to_playlist, access, uploaded, playlist, run)))
        for name, step in steps:
            try:
                step()
            except YouTubeError as exc:
                hint = " (custom thumbnails need a verified channel)" if name == "thumbnail" else ""
                result.add(f"{name}-failed", f"{item.name}: {exc}{hint}; add it in YouTube Studio", Severity.WARNING)
    return result
