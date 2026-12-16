"""`mediaforge validate`: a rendered video is checked before it is published (MF-DEC-007)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from test_pipeline import BOOK, TIMINGS, Fake, _settings

from mediaforge import cli, pipeline, validate
from mediaforge.config import Settings

SCRIPT = """---
book: example-handbook
subject:
  kind: overview
target_seconds: 9
status: approved
---

# Example Handbook: overview

## 1. Title

- layout: title

A first sentence.

## 2. Closing

- layout: closing

Start. Then record the decision.
"""

WORDS = {1: ["A", "first", "sentence."], 2: ["Start.", "Then", "record", "the", "decision."]}


class FakeProbe(validate.Probe):
    def __init__(self, seconds: float = 9.0, lufs: float = -16.2, peak: float = -2.0, comment: str = "") -> None:
        self.seconds, self.lufs, self.peak = seconds, lufs, peak
        self.comment = comment or Settings().publish.disclosure

    def media(self, path: Path) -> dict[str, Any]:
        if path.suffix == ".mp3":
            return {"format": {"tags": {"title": "t", "comment": self.comment}}}
        return {
            "format": {"duration": str(self.seconds)},
            "streams": [{"codec_type": "video", "width": 1920, "height": 1080}],
        }

    def loudness(self, path: Path) -> tuple[float, float]:
        return self.lufs, self.peak


@pytest.fixture
def built(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(pipeline.shutil, "which", lambda name, path=None: f"/usr/bin/{name}")
    book = tmp_path / "books" / "handbook-example-architecture"
    (book / "video" / "overview").mkdir(parents=True)
    (book / "video" / "overview" / "script.md").write_text(SCRIPT, encoding="utf-8")
    (book / "book.yaml").write_text(
        BOOK + 'repository:\n  url: "https://github.com/someone/handbook-example"\n', encoding="utf-8"
    )
    (tmp_path / "voice.wav").write_bytes(b"RIFF")
    out = tmp_path / "mediaforge-out" / "example-handbook" / "overview"
    out.mkdir(parents=True)
    (out / "narration.wav").write_bytes(b"RIFF")
    (out / "narration.mp3").write_bytes(b"ID3")
    timings = json.loads(json.dumps(TIMINGS))
    for scene in timings["scenes"]:
        words = WORDS[scene["scene"]]
        scene["sentences"] = [{"text": " ".join(words), "start": scene["start"], "end": scene["end"]}]
        step = (scene["end"] - scene["start"]) / len(words)
        scene["words"] = [
            {"text": w, "start": scene["start"] + i * step, "end": scene["start"] + (i + 1) * step}
            for i, w in enumerate(words)
        ]
    (out / "timings.json").write_text(json.dumps(timings), encoding="utf-8")
    (out / "qa.json").write_text(
        json.dumps({"retake": [], "scenes": [{"scene": 1, "wer": 0.0}, {"scene": 2, "wer": 0.02}]})
    )
    result = pipeline.render(["example"], _settings(tmp_path), root=tmp_path, runner=Fake())
    assert result.problems == []
    return tmp_path, out


def _codes(result: Any) -> list[str]:
    return [p.code for p in result.problems if p.severity.value == "error"]


def test_a_good_video_passes(built: tuple[Path, Path]) -> None:
    root, out = built
    result = validate.validate(["example"], _settings(root), root=root, probe=FakeProbe())
    assert _codes(result) == []
    assert [p.code for p in result.problems] == ["no-commit"]  # the test book is not a git checkout
    assert result.artifacts == [str(out / "video.mp4")]


def test_each_fault_is_named(built: tuple[Path, Path]) -> None:
    root, out = built
    (out / "poster.jpg").write_bytes(b"changed")
    (out / "qa.json").write_text(json.dumps({"scenes": [{"scene": 2, "wer": 0.2}]}))
    probe = FakeProbe(seconds=20.0, lufs=-20.0, peak=0.0, comment="no note")
    codes = _codes(validate.validate(["example"], _settings(root), root=root, probe=probe))
    assert codes == ["checksum", "wer", "duration", "loudness", "loudness", "no-disclosure"]
    settings = _settings(root)
    (root / "books" / "handbook-example-architecture" / "book.yaml").write_text(BOOK, encoding="utf-8")
    assert "stale" in _codes(validate.validate(["example"], settings, root=root, probe=FakeProbe()))


def test_missing_files_and_bad_books_are_reported(built: tuple[Path, Path]) -> None:
    root, out = built
    (out / "manifest.json").unlink()
    result = validate.validate(["example", "other"], _settings(root), root=root, probe=FakeProbe())
    assert _codes(result) == ["missing-file", "bad-input"]


def test_order_problems() -> None:
    timings = {
        "scenes": [
            {
                "scene": 1,
                "start": 0.0,
                "end": 2.0,
                "sentences": [{"start": 0.0, "end": 2.0}],
                "words": [{"start": 1.0, "end": 1.5}, {"start": 0.2, "end": 0.4}],
            },
            {"scene": 2, "start": 1.0, "end": 3.0, "sentences": [{"start": 1.0, "end": 0.5}]},
        ]
    }
    vtt = "WEBVTT\n\n00:00:02.000 --> 00:00:01.000\nA\n\n00:00:01.000 --> 00:00:09.000\nB\n"
    found = validate.order_problems(timings, vtt, 5.0)
    assert found == [
        "scene 1: a word at 0.20 s is out of order",
        "scene 2 starts before the previous one ends",
        "scene 2: a sentence at 1.00 s is out of order",
        "the caption at 2.00 s is out of order",
        "the last caption ends at 9.00 s, after the video (5.00 s)",
    ]
    assert validate.order_problems({"scenes": []}, "WEBVTT\n", 1.0) == ["captions.vtt has no cues"]


def test_the_probe_reads_ffmpeg_output() -> None:
    text = "noise\n[Parsed_ebur128_0] Summary:\n\n  Integrated loudness:\n    I:         -16.4 LUFS\n"
    text += "  True peak:\n    Peak:       -1.7 dBFS\n"
    probe = validate.Probe(run=lambda command: text if "ebur128=peak=true" in command else '{"format": {}}')
    assert probe.loudness(Path("v.mp4")) == (-16.4, -1.7)
    assert probe.media(Path("v.mp4")) == {"format": {}}
    with pytest.raises(ValueError, match="no loudness summary"):
        validate.Probe(run=lambda command: "").loudness(Path("v.mp4"))
    assert "Python" in validate.capture(["python3", "--version"]) or validate.capture(["python3", "--version"])


def test_cli_validate(built: tuple[Path, Path], capsys: pytest.CaptureFixture[str]) -> None:
    root, _ = built
    (root / "mediaforge.toml").write_text('[sources]\nbooks = "books"\n', encoding="utf-8")
    code = cli.main(["validate", "nothing", "--root", str(root), "--json"])
    assert code == 1 and json.loads(capsys.readouterr().out)["problems"][0]["code"] == "bad-input"
