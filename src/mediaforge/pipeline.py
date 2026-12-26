"""``mediaforge narrate``, ``podcast`` and ``render``: the book video from start to end, on any system.

They run the tools of this checkout (``tools/narrate``, ``tools/render``) with the settings of
MF-DEC-013, so nothing about a machine, a person or a book is written here. Narration needs the
voice profile (``voice.reference`` and ``voice.consent``) and, to be fast, an NVIDIA GPU
(MF-DEC-004); rendering needs Node.js and FFmpeg. Each book's files go to
``<output.folder>/<book>/``; nothing there is committed (MF-DEC-005, MF-DEC-008).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from coreforge.result import Result, Severity
from diagramforge import __version__ as diagramforge_version

from . import __version__
from . import card as cards
from . import figure as figures
from . import script as scriptmd
from . import source as sources
from .compose import compose_command, late_starts
from .config import Settings, as_dict

PRODUCT = "mediaforge"
ENVIRONMENTS = ("chatterbox", "whisper")  # the blind test's exact pins, one environment each
STALE_LOCK_SECONDS = 600
TELEMETRY_OFF = {"HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HF_HUB_DISABLE_TELEMETRY": "1"}

Runner = Callable[[Sequence[str], Path | None, Mapping[str, str] | None], int]


def run(command: Sequence[str], cwd: Path | None = None, env: Mapping[str, str] | None = None) -> int:
    """Run a step with its output on the terminal; the exit code tells how it went."""
    print("==", " ".join(str(part) for part in command), file=sys.stderr, flush=True)
    merged = {**os.environ, "PYTHONUTF8": "1", **(env or {})}
    return subprocess.run(list(command), cwd=cwd, env=merged, check=False).returncode


def tools_folder(environ: Mapping[str, str] | None = None) -> Path:
    """``tools/`` of this checkout, or ``MEDIAFORGE_TOOLS``."""
    env = os.environ if environ is None else environ
    if env.get("MEDIAFORGE_TOOLS"):
        return Path(env["MEDIAFORGE_TOOLS"])
    return Path(__file__).resolve().parents[2] / "tools"


def cache_folder(settings: Settings, environ: Mapping[str, str] | None = None) -> Path:
    """``output.cache``, else the user's cache folder (``%LOCALAPPDATA%`` or ``$XDG_CACHE_HOME``)."""
    env = os.environ if environ is None else environ
    if settings.output.cache:
        return Path(settings.output.cache)
    if os.name == "nt" and env.get("LOCALAPPDATA"):
        return Path(env["LOCALAPPDATA"]) / "mediaforge" / "cache"
    return Path(env.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "mediaforge"


def venv_python(venv: Path, windows: bool | None = None) -> Path:
    windows = os.name == "nt" if windows is None else windows
    return venv / "Scripts" / "python.exe" if windows else venv / "bin" / "python"


def find_book(name: str, settings: Settings, root: Path) -> Path:
    """A source repository (MF-DEC-015): a path, a folder under ``sources.repositories``, or the one
    folder there whose hyphenated name contains ``name`` (``solutions`` finds
    ``handbook-solutions-architecture``). A source has ``mediaforge.yaml`` or ``book.yaml``."""
    given = Path(name)
    if sources.is_source(given):
        return given
    folder = Path(settings.sources.repositories)
    folder = folder if folder.is_absolute() else root / folder
    if sources.is_source(folder / name):
        return folder / name
    found = (
        sorted(p for p in folder.iterdir() if sources.is_source(p) and name in p.name.split("-"))
        if folder.is_dir()
        else []
    )
    if len(found) == 1:
        return found[0]
    if found:
        raise ValueError(f"{name!r} matches several repositories in {folder}: {', '.join(p.name for p in found)}")
    raise ValueError(
        f"no source {name!r}: not a repository with {sources.DESCRIPTOR} or {sources.BOOK},"
        f" nor one under {folder} (sources.repositories)"
    )


@dataclass
class Video:
    """One book video: where its script is and where its files go."""

    repo: Path
    folder: str  # under video/: overview, a chapter stem, cases/<slug>, documents/<slug>
    script: Path
    name: str
    title: str
    out: Path
    meta: dict[str, str] = field(default_factory=dict)


def video(repo: Path, folder: str, settings: Settings, root: Path) -> Video:
    """Absolute paths, because the tools run in their own folders."""
    repo, root = repo.resolve(), root.resolve()
    script = repo / "video" / folder / "script.md"
    if not script.is_file():
        raise ValueError(f"{script} not found: pull the book repository, or check --video")
    text = script.read_text(encoding="utf-8")
    parsed = scriptmd.parse(text)
    if problems := scriptmd.subject_problems(parsed.meta):
        raise ValueError(f"{script}: {problems[0]}")
    name = parsed.meta.get("book") or repo.name
    title = next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), name)
    out = Path(settings.output.folder)
    out = out if out.is_absolute() else root / out
    return Video(repo, folder, script, name, title, out / name / folder, dict(parsed.meta))


def reference(settings: Settings, root: Path) -> Path:
    if not settings.voice.reference:
        raise ValueError("voice.reference is not set: point it at your reference recording (mediaforge init)")
    if not settings.voice.consent.strip():
        raise ValueError("voice.consent is empty: MediaForge narrates only a voice whose use is consented")
    path = Path(settings.voice.reference)
    path = path if path.is_absolute() else root / path
    path = path.resolve()
    if not path.is_file():
        raise ValueError(f"the reference recording {path} (voice.reference) does not exist")
    return path


def _required(*tools: str) -> list[str]:
    return [tool for tool in tools if shutil.which(tool) is None]


def environments(
    settings: Settings, tools: Path, runner: Runner, environ: Mapping[str, str] | None = None
) -> dict[str, Path]:
    """The Python of each narration environment, created and synced with uv."""
    envs = cache_folder(settings, environ) / "envs"
    pythons = {}
    for name in ENVIRONMENTS:
        venv = envs / name
        if not venv_python(venv).exists() and runner(["uv", "venv", str(venv), "--python", "3.12"], None, None):
            raise RuntimeError(f"could not create the {name} environment in {venv}")
        requirements = tools / "voice-blindtest" / f"requirements-{name}.txt"
        install = ["uv", "pip", "install", "--python", str(venv_python(venv)), "-r", str(requirements)]
        if runner([*install, "--torch-backend", "auto"], None, None):
            raise RuntimeError(f"could not install the {name} environment from {requirements}")
        pythons[name] = venv_python(venv)
    return pythons


def digest(*parts: str | bytes | Path) -> str:
    """One SHA-256 of texts, bytes and file contents: what a result depends on."""
    hasher = hashlib.sha256()
    for part in parts:
        data = part.read_bytes() if isinstance(part, Path) else part.encode() if isinstance(part, str) else part
        hasher.update(hashlib.sha256(data).digest())
    return hasher.hexdigest()


def narration_key(item: Video, ref: Path, settings: Settings, tools: Path) -> str:
    voice, narrate_tool = settings.voice, tools / "narrate"
    choices = f"{voice.engine}|{voice.language}|{voice.seed}|{voice.model_revision}|{settings.quality.max_wer}"
    return digest(item.script, ref, choices, narrate_tool / "narrate.py", narrate_tool / "check.py")


def video_key(item: Video, settings: Settings, tools: Path) -> str:
    origin = sources.read(item.repo)
    inputs = [item.script, item.repo / origin.descriptor, item.out / "timings.json", item.out / "narration.wav"]
    # A chapter video also draws from its chapter (heading, figure captions) and the book's figures.
    parsed = scriptmd.parse(item.script.read_text(encoding="utf-8"))
    extra = [item.repo / parsed.meta["subject.source"]] if parsed.meta.get("subject.source") else []
    drawn = figures.names([scene.fields for scene in parsed.scenes])
    extra += [origin.figure(name) for name in drawn]
    if drawn:
        extra += origin.style_files()  # the house style
    extra += [origin.card(name) for name in cards.names([scene.fields for scene in parsed.scenes])]
    inputs += [path for path in extra if path.is_file()]  # compose reports a missing figure or card
    code = [Path(__file__).with_name(name) for name in ("compose.py", "figure.py", "card.py")]
    code.append(tools / "render" / "package-lock.json")
    versions = f"{__version__}|diagramforge {diagramforge_version}"
    return digest(*inputs, *code, json.dumps(as_dict(settings)["output"], sort_keys=True), versions)


def _cached(out: Path, key_file: str, result_file: str, key: str) -> bool:
    stored = out / key_file
    return (out / result_file).is_file() and stored.is_file() and stored.read_text(encoding="utf-8").strip() == key


def _retakes(out: Path) -> list[int]:
    qa = out / "qa.json"
    return [int(n) for n in json.loads(qa.read_text(encoding="utf-8")).get("retake", [])] if qa.is_file() else []


def narrate(
    books: Sequence[str],
    settings: Settings,
    *,
    root: Path = Path("."),
    video_dir: str = "overview",
    scenes: str = "",
    allow_draft: bool = False,
    mp3: bool = True,
    force: bool = False,
    runner: Runner = run,
    environ: Mapping[str, str] | None = None,
) -> Result:
    """Narrate each book's script, check it with Whisper and narrate again the scenes that fail."""
    result = Result(command="narrate", product=PRODUCT)
    try:
        ref = reference(settings, root)
        videos = [video(find_book(book, settings, root), video_dir, settings, root) for book in books]
    except ValueError as exc:
        result.add("bad-input", str(exc))
        return result
    if missing := _required("uv"):
        result.add("missing-tool", f"{', '.join(missing)} not found on PATH: see mediaforge doctor")
        return result
    tools = tools_folder(environ)
    try:
        pythons = environments(settings, tools, runner, environ)
    except RuntimeError as exc:
        result.add("environment", str(exc))
        return result
    if settings.voice.model_revision == "main":
        note = "voice.model_revision is main: a new upload of the model can change the voice; pin the"
        result.add("unpinned-model", f"{note} model_revision of metrics.json", Severity.WARNING)
    env = {"HF_HUB_DISABLE_TELEMETRY": "1", "HF_HUB_DISABLE_SYMLINKS_WARNING": "1"}
    for item in videos:
        key = narration_key(item, ref, settings, tools)
        if not scenes and not force and _cached(item.out, "narration.key", "narration.wav", key):
            result.add("cached", f"{item.name}: the narration is up to date", Severity.INFO)
            result.artifacts.append(str(item.out / "narration.wav"))
            if mp3 and not (item.out / "narration.mp3").is_file():
                exported = podcast([str(item.repo)], settings, root=root, video_dir=video_dir, runner=runner)
                result.extend(exported.problems)
                result.artifacts += exported.artifacts
            continue
        # Narrating costs GPU minutes: a script whose screen would stay empty is fixed first.
        if late := late_starts(scriptmd.parse(item.script.read_text(encoding="utf-8"))):
            for problem in late:
                result.add("late-start", f"{item.name}/{item.folder}: {problem}", file=str(item.script))
            continue
        (item.out / "narration.key").unlink(missing_ok=True)
        wanted, retake, failed = scenes, [], False
        for attempt in range(max(settings.quality.attempts, 1)):
            command = [str(pythons["chatterbox"]), str(tools / "narrate" / "narrate.py"), "--script", str(item.script)]
            command += ["--ref", str(ref), "--out", str(item.out), "--seed", str(settings.voice.seed + attempt)]
            command += ["--language", settings.voice.language, "--revision", settings.voice.model_revision]
            command += ["--scenes", wanted] if wanted else []
            command += ["--allow-draft"] if allow_draft else []
            if runner(command, tools / "narrate", env):
                failed = True
                break
            check = [str(pythons["whisper"]), str(tools / "narrate" / "check.py"), "--out", str(item.out)]
            (item.out / "qa.json").unlink(missing_ok=True)
            runner([*check, "--max-wer", str(settings.quality.max_wer)], tools / "narrate", env)
            if not (item.out / "qa.json").is_file():
                result.add("check-failed", f"{item.name}: the Whisper check wrote no qa.json", Severity.WARNING)
                break
            retake = _retakes(item.out)
            if not retake:
                break
            wanted = ",".join(str(n) for n in retake)  # the next attempt narrates only these, with another seed
        if failed:
            result.add("narrate-failed", f"{item.name}: narration failed", file=str(item.script))
            result.data.setdefault("failed", []).append(item.name)
            continue
        if retake:
            note = f"{item.name}: scenes {retake} are above quality.max_wer after {settings.quality.attempts} takes"
            result.add("retake", f"{note}; listen to them (see {item.out / 'qa.json'})", Severity.WARNING)
        elif not scenes:
            (item.out / "narration.key").write_text(key + "\n", encoding="utf-8")
        result.artifacts.append(str(item.out / "narration.wav"))
        if mp3:
            exported = podcast(
                [str(item.repo)], settings, root=root, video_dir=video_dir, runner=runner, python=pythons["whisper"]
            )
            result.extend(exported.problems)
            result.artifacts += exported.artifacts
    return result


def podcast(
    books: Sequence[str],
    settings: Settings,
    *,
    root: Path = Path("."),
    video_dir: str = "overview",
    runner: Runner = run,
    python: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> Result:
    """The podcast MP3 of each narrated book (MF-DEC-011), with the AI-voice note in its tags."""
    result = Result(command="podcast", product=PRODUCT)
    if _required("ffmpeg"):
        result.add("missing-tool", "ffmpeg not found on PATH: no MP3 (see mediaforge doctor)")
        return result
    tools = tools_folder(environ)
    for book in books:
        try:
            item = video(find_book(book, settings, root), video_dir, settings, root)
        except ValueError as exc:
            result.add("bad-input", str(exc))
            continue
        if not (item.out / "narration.wav").is_file():
            result.add("missing-input", f"{item.out / 'narration.wav'} not found: run mediaforge narrate first")
            continue
        out = settings.output
        command = [str(python or sys.executable), str(tools / "narrate" / "podcast.py"), "--out", str(item.out)]
        command += ["--title", item.title, "--comment", settings.publish.disclosure]
        command += ["--lufs", str(out.loudness), "--true-peak", str(out.true_peak), "--lra", str(out.loudness_range)]
        command += ["--kbps", str(out.mp3_kbps)]
        if runner(command, None, None):
            result.add("podcast-failed", f"{item.name}: the MP3 export failed")
            continue
        result.artifacts.append(str(item.out / "narration.mp3"))
    return result


MANIFEST_FILES = ("video.mp4", "poster.jpg", "captions.vtt", "narration.mp3")


def script_commit(item: Video) -> str:
    """The last commit of the script, or empty when the book is not a git checkout."""
    git = shutil.which("git")
    if not git:
        return ""
    command = [
        git,
        "-C",
        str(item.repo),
        "log",
        "-1",
        "--format=%H",
        "--",
        item.script.relative_to(item.repo).as_posix(),
    ]
    try:
        found = subprocess.run(command, capture_output=True, text=True, check=False)
    except OSError:
        return ""
    return found.stdout.strip() if found.returncode == 0 else ""


def write_manifest(item: Video) -> dict[str, object]:
    """``manifest.json``: the SHA-256 of each file of the video and the script it came from (MF-DEC-007)."""
    files = {
        name: hashlib.sha256((item.out / name).read_bytes()).hexdigest()
        for name in MANIFEST_FILES
        if (item.out / name).is_file()
    }
    manifest: dict[str, object] = {
        "video": item.folder,
        "script": item.script.relative_to(item.repo).as_posix(),
        "script_commit": script_commit(item),
        "files": files,
    }
    (item.out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def clear_stale_locks(cache: Path, now: float | None = None, age: float = STALE_LOCK_SECONDS) -> list[str]:
    """Remove the browser install locks a killed HyperFrames render leaves behind: later renders
    wait on them forever without a message. Only those older than ``age`` seconds go."""
    if not cache.is_dir():
        return []
    now = time.time() if now is None else now
    removed = []
    for path in cache.glob(".chrome*"):
        stale = path.name.startswith((".chrome.install", ".chrome-staging-")) and now - path.stat().st_mtime > age
        if not stale:
            continue
        shutil.rmtree(path, ignore_errors=True) if path.is_dir() else path.unlink(missing_ok=True)
        removed.append(path.name)
    return removed


def _hyperframes(tools: Path) -> str:
    found = shutil.which("hyperframes", path=str(tools / "render" / "node_modules" / ".bin"))
    return found or str(tools / "render" / "node_modules" / ".bin" / "hyperframes")


def render(
    books: Sequence[str],
    settings: Settings,
    *,
    root: Path = Path("."),
    video_dir: str = "overview",
    force: bool = False,
    runner: Runner = run,
    environ: Mapping[str, str] | None = None,
) -> Result:
    """Compose, render, level, poster and captions of each narrated book (MF-DEC-002, MF-DEC-007)."""
    result = Result(command="render", product=PRODUCT)
    try:
        videos = [video(find_book(book, settings, root), video_dir, settings, root) for book in books]
    except ValueError as exc:
        result.add("bad-input", str(exc))
        return result
    if missing := _required("node", "npm", "ffmpeg"):
        result.add("missing-tool", f"{', '.join(missing)} not found on PATH: see mediaforge doctor")
        return result
    tools = tools_folder(environ)
    npm = shutil.which("npm") or "npm"
    if runner([npm, "ci", "--no-audit", "--no-fund"], tools / "render", None):
        result.add("install-failed", "npm ci failed in tools/render (HyperFrames)")
        return result
    for name in clear_stale_locks(Path.home() / ".cache" / "hyperframes"):
        result.add("stale-lock", f"removed {name} left by a killed render", Severity.INFO)
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    out = settings.output
    for item in videos:
        files = [str(item.out / name) for name in ("video.mp4", "poster.jpg", "captions.vtt")]
        ready = all((item.out / name).is_file() for name in ("narration.wav", "timings.json"))
        key = video_key(item, settings, tools) if ready else ""  # compose reports what is missing
        if key and not force and _cached(item.out, "video.key", "video.mp4", key):
            result.add("cached", f"{item.name}: the video is up to date", Severity.INFO)
            result.artifacts += files
            continue
        (item.out / "video.key").unlink(missing_ok=True)
        project = item.out / "project"
        composed = compose_command(item.repo, video_dir, item.out, project, settings)
        if composed.problems:
            result.extend(composed.problems)
            continue
        draft, final = item.out / "render.mp4", item.out / "video.mp4"
        steps = [
            [_hyperframes(tools), "render", str(project), "-o", str(draft), "--quiet"],
            [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(draft), "-c:v", "copy", "-af",
             f"loudnorm=I={out.loudness}:TP={out.true_peak}:LRA={out.loudness_range}", "-ar", "48000",
             "-c:a", "aac", "-b:a", f"{out.aac_kbps}k", "-movflags", "+faststart", str(final)],
            [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-ss", str(out.poster_at), "-i", str(final),
             "-frames:v", "1", "-q:v", "2", str(item.out / "poster.jpg")],
        ]  # fmt: skip
        failed = next((step for step in steps if runner(step, tools / "render", TELEMETRY_OFF)), None)
        if failed is not None:
            result.add("render-failed", f"{item.name}: {Path(failed[0]).name} failed", file=str(project))
            continue
        shutil.copyfile(project / "captions.vtt", item.out / "captions.vtt")
        draft.unlink(missing_ok=True)  # the step before loudness; video.mp4 is the result
        write_manifest(item)
        (item.out / "video.key").write_text(key + "\n", encoding="utf-8")
        result.artifacts += files
    return result


def build(
    books: Sequence[str],
    settings: Settings,
    *,
    root: Path = Path("."),
    video_dir: str = "overview",
    narration: bool = True,
    force: bool = False,
    runner: Runner = run,
    environ: Mapping[str, str] | None = None,
) -> Result:
    """Narrate (with its MP3) then render each book; a book whose narration failed is not rendered."""
    result = Result(command="build", product=PRODUCT)
    ready = list(books)
    if narration:
        narrated = narrate(books, settings, root=root, video_dir=video_dir, force=force, runner=runner, environ=environ)
        result.extend(narrated.problems)
        result.artifacts += narrated.artifacts
        if any(p.code in ("bad-input", "missing-tool", "environment") for p in narrated.problems):
            return result
        failed = set(narrated.data.get("failed", []))
        ready = [b for b in books if video(find_book(b, settings, root), video_dir, settings, root).name not in failed]
    if ready:
        rendered = render(ready, settings, root=root, video_dir=video_dir, force=force, runner=runner, environ=environ)
        result.extend(rendered.problems)
        result.artifacts += rendered.artifacts
    return result
