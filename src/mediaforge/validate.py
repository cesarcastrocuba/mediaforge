"""``mediaforge validate``: is a rendered video fit to publish? (MF-DEC-007)

For each book video it checks, without making anything: the files are there and match
``manifest.json``; the video is up to date with its script and settings; the narration passed the
word error rate limit; duration, loudness and picture size are in range; scenes, sentences, words
and captions run in order; the AI-voice note is in the closing scene and the MP3 tags. Errors block
``publish``; warnings are for a person to look at.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from coreforge.result import Result, Severity

from . import pipeline
from . import script as scriptmd
from .compose import late_starts
from .config import Settings

PRODUCT = "mediaforge"
LOUDNESS_TOLERANCE = 1.0  # LU around output.loudness
PEAK_TOLERANCE = 0.5  # dB above output.true_peak
CUE = re.compile(r"^(\d\d):(\d\d):(\d\d)\.(\d{3}) --> (\d\d):(\d\d):(\d\d)\.(\d{3})$")

Capture = Callable[[Sequence[str]], str]  # runs a command, returns stdout and stderr


def capture(command: Sequence[str]) -> str:
    done = subprocess.run(list(command), capture_output=True, text=True, check=False)
    return done.stdout + done.stderr


@dataclass
class Probe:
    """What FFmpeg says about a file."""

    run: Capture = capture

    def media(self, path: Path) -> dict[str, Any]:
        ffprobe = shutil.which("ffprobe") or "ffprobe"
        command = [ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)]
        data: dict[str, Any] = json.loads(self.run(command) or "{}")
        return data

    def loudness(self, path: Path) -> tuple[float, float]:
        """Integrated loudness (LUFS) and true peak (dBTP) by EBU R128."""
        ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
        text = self.run(
            [ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"]
        )
        summary = text[text.rfind("Summary:") :]
        integrated = re.search(r"I:\s+(-?[\d.]+) LUFS", summary)
        peak = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summary)
        if not integrated or not peak:
            raise ValueError(f"FFmpeg printed no loudness summary for {path}")
        return float(integrated.group(1)), float("-inf") if peak.group(1) == "-inf" else float(peak.group(1))


def _seconds(parts: Sequence[str]) -> float:
    hours, minutes, secs, millis = (int(p) for p in parts)
    return hours * 3600 + minutes * 60 + secs + millis / 1000


def cue_times(vtt: str) -> list[tuple[float, float]]:
    return [
        (_seconds(m.groups()[:4]), _seconds(m.groups()[4:]))
        for line in vtt.splitlines()
        if (m := CUE.match(line.strip()))
    ]


def order_problems(timings: dict[str, Any], vtt: str, seconds: float) -> list[str]:
    """Scenes, sentences, words and cues that overlap, run backwards or pass the end of the video."""
    found: list[str] = []
    last = -1.0
    for scene in timings.get("scenes", []):
        if scene["start"] < last:
            found.append(f"scene {scene['scene']} starts before the previous one ends")
        spans = [(s["start"], s["end"], "sentence") for s in scene.get("sentences", [])]
        spans += [(w["start"], w["end"], "word") for w in scene.get("words", [])]
        for kind in ("sentence", "word"):
            at = scene["start"] - 0.05
            for start, end, what in spans:
                if what != kind:
                    continue
                if start < at - 0.05 or end < start:
                    found.append(f"scene {scene['scene']}: a {kind} at {start:.2f} s is out of order")
                    break
                at = end
        last = scene["end"]
    cues = cue_times(vtt)
    if not cues:
        found.append("captions.vtt has no cues")
    for (start, end), (following, _) in zip(cues, cues[1:], strict=False):
        if end < start or following < start:
            found.append(f"the caption at {start:.2f} s is out of order")
            break
    if cues and seconds and cues[-1][1] > seconds + 0.05:
        found.append(f"the last caption ends at {cues[-1][1]:.2f} s, after the video ({seconds:.2f} s)")
    return found


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_video(item: pipeline.Video, settings: Settings, tools: Path, probe: Probe, result: Result) -> None:
    out, name = item.out, item.name
    where = str(out)

    def error(code: str, message: str) -> None:
        result.add(code, f"{name}/{item.folder}: {message}", file=where)

    def warn(code: str, message: str) -> None:
        result.add(code, f"{name}/{item.folder}: {message}", Severity.WARNING, file=where)

    missing = [
        f
        for f in ("video.mp4", "poster.jpg", "captions.vtt", "manifest.json", "timings.json", "qa.json")
        if not (out / f).is_file()
    ]
    if missing:
        error("missing-file", f"{', '.join(missing)} not found: run mediaforge build")
        return
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    for file, digest in manifest.get("files", {}).items():
        if not (out / file).is_file() or _sha(out / file) != digest:
            error("checksum", f"{file} does not match manifest.json")
    if not (out / "narration.mp3").is_file():
        warn("no-mp3", "narration.mp3 not found: no podcast episode")
    if not manifest.get("script_commit"):
        warn("no-commit", "manifest.json names no script commit: is the book a git checkout?")

    key = (out / "video.key").read_text(encoding="utf-8").strip() if (out / "video.key").is_file() else ""
    if key != pipeline.video_key(item, settings, tools):
        error("stale", "the video is older than its script, narration or settings: run mediaforge render")

    qa = json.loads((out / "qa.json").read_text(encoding="utf-8"))
    over = [s["scene"] for s in qa.get("scenes", []) if s["wer"] > settings.quality.max_wer]
    if over:
        error("wer", f"scenes {over} are above quality.max_wer ({settings.quality.max_wer:.0%}): narrate them again")

    data = probe.media(out / "video.mp4")
    seconds = float(data.get("format", {}).get("duration", 0) or 0)
    video: dict[str, Any] = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    if (video.get("width"), video.get("height")) != (settings.output.width, settings.output.height):
        error(
            "size",
            f"the picture is {video.get('width')}x{video.get('height')}, not {settings.output.width}x{settings.output.height}",
        )
    target = float(item.meta.get("target_seconds", 0) or 0)
    tolerance = settings.quality.duration_tolerance
    if target and not target * (1 - tolerance) <= seconds <= target * (1 + tolerance):
        error("duration", f"{seconds:.1f} s is more than {tolerance:.0%} away from target_seconds {target:.0f}")

    integrated, peak = probe.loudness(out / "video.mp4")
    if abs(integrated - settings.output.loudness) > LOUDNESS_TOLERANCE:
        error("loudness", f"{integrated:.1f} LUFS, expected {settings.output.loudness:.1f} ± {LOUDNESS_TOLERANCE}")
    if peak > settings.output.true_peak + PEAK_TOLERANCE:
        error("loudness", f"true peak {peak:.1f} dBTP above {settings.output.true_peak:.1f}")

    for problem in late_starts(scriptmd.parse(item.script.read_text(encoding="utf-8"))):
        warn("late-start", problem)

    timings = json.loads((out / "timings.json").read_text(encoding="utf-8"))
    for problem in order_problems(timings, (out / "captions.vtt").read_text(encoding="utf-8"), seconds):
        error("order", problem)
    if not all("words" in scene for scene in timings.get("scenes", [])):
        warn("no-word-times", "timings.json has no word times: captions follow estimated sentence times")

    disclosure = settings.publish.disclosure
    page = out / "project" / "index.html"
    if not page.is_file() or disclosure not in page.read_text(encoding="utf-8").replace("&#x27;", "'"):
        error("no-disclosure", "the closing scene does not carry publish.disclosure")
    if (out / "narration.mp3").is_file():
        tags = probe.media(out / "narration.mp3").get("format", {}).get("tags", {})
        if disclosure not in tags.values():
            error("no-disclosure", "the MP3 comment does not carry publish.disclosure: run mediaforge podcast")
    result.add(
        "checked",
        f"{name}/{item.folder}: files and sums, up to date, WER, {seconds:.1f} s, {integrated:.1f} LUFS "
        f"and {peak:.1f} dBTP, {video.get('width')}x{video.get('height')}, order of scenes, words and "
        "captions, AI-voice note",
        Severity.INFO,
        file=where,
    )


def validate(
    books: Sequence[str],
    settings: Settings,
    *,
    root: Path = Path("."),
    video_dir: str = "overview",
    probe: Probe | None = None,
) -> Result:
    result = Result(command="validate", product=PRODUCT)
    probe = probe or Probe()
    tools = pipeline.tools_folder()
    for book in books:
        try:
            item = pipeline.video(pipeline.find_book(book, settings, root), video_dir, settings, root)
        except ValueError as exc:
            result.add("bad-input", str(exc))
            continue
        try:
            check_video(item, settings, tools, probe, result)
        except (ValueError, OSError, json.JSONDecodeError) as exc:
            result.add("unreadable", f"{item.name}/{item.folder}: {exc}", file=str(item.out))
        else:
            result.artifacts.append(str(item.out / "video.mp4"))
    return result
