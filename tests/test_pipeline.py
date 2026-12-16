"""`mediaforge narrate`, `podcast` and `render` drive the tools with the settings, on any system."""

from __future__ import annotations

import json
import os
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from mediaforge import cli, pipeline
from mediaforge.config import Output, Settings, Sources, Voice

SCRIPT = """---
book: example-handbook
kind: trailer
status: approved
---

# Example Handbook: trailer

## 1. Title

- layout: title

A first sentence.

## 2. Parts

- layout: list
- screen: Requirement | Decision

Start with a requirement. Then record the decision.
"""

BOOK = 'title: "Example Handbook"\ncatalog:\n  summary: "A handbook."\n'
TIMINGS = {
    "seconds": 6.0,
    "scenes": [
        {"scene": 1, "start": 0.0, "end": 2.0, "sentences": [{"text": "A first sentence.", "start": 0, "end": 2}]},
        {"scene": 2, "start": 3.0, "end": 6.0, "sentences": [{"text": "Start.", "start": 3, "end": 6}]},
    ],
}


class Fake:
    """Records each step and writes what the real tool would."""

    def __init__(self, retakes: list[list[int]] | None = None, fail: str = "") -> None:
        self.commands: list[list[str]] = []
        self.retakes = list(retakes or [])
        self.fail = fail

    def __call__(self, command: Sequence[str], cwd: Path | None, env: Mapping[str, str] | None) -> int:
        command = [str(part) for part in command]
        self.commands.append(command)
        joined = " ".join(command)
        if self.fail and self.fail in joined:
            return 1
        if "narrate.py" in joined:
            out = Path(command[command.index("--out") + 1]) / "example-handbook"
            out.mkdir(parents=True, exist_ok=True)
            (out / "narration.wav").write_bytes(b"RIFF")
            (out / "timings.json").write_text(json.dumps(TIMINGS), encoding="utf-8")
        elif "check.py" in joined:
            out = Path(command[command.index("--out") + 1])
            retake = self.retakes.pop(0) if self.retakes else []
            (out / "qa.json").write_text(json.dumps({"retake": retake}), encoding="utf-8")
            return 1 if retake else 0
        elif command[-1].endswith((".mp4", ".jpg", ".mp3")):
            Path(command[-1]).write_bytes(b"x")
        return 0


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    book = tmp_path / "books" / "handbook-example-architecture"
    (book / "video" / "trailer").mkdir(parents=True)
    (book / "video" / "trailer" / "script.md").write_text(SCRIPT, encoding="utf-8")
    (book / "book.yaml").write_text(BOOK, encoding="utf-8")
    (tmp_path / "voice.wav").write_bytes(b"RIFF")
    monkeypatch.setenv("HOME", str(tmp_path))  # the HyperFrames cache of the render steps
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setattr(pipeline.shutil, "which", lambda name, path=None: f"/usr/bin/{name}")
    return tmp_path


def _settings(root: Path, **voice: str) -> Settings:
    values = {"reference": "voice.wav", "consent": "My own voice, my consent.", **voice}
    return Settings(sources=Sources(books="books"), voice=Voice(**values), output=Output(cache=str(root / "cache")))


def test_books_are_found_by_path_folder_or_name_part(project: Path) -> None:
    settings = _settings(project)
    repo = project / "books" / "handbook-example-architecture"
    assert pipeline.find_book(str(repo), settings, project) == repo
    assert pipeline.find_book("handbook-example-architecture", settings, project) == repo
    assert pipeline.find_book("example", settings, project) == repo
    with pytest.raises(ValueError, match="no book 'other'"):
        pipeline.find_book("other", settings, project)


def test_environment_python_follows_the_system() -> None:
    assert pipeline.venv_python(Path("env"), windows=True) == Path("env/Scripts/python.exe")
    assert pipeline.venv_python(Path("env"), windows=False) == Path("env/bin/python")


@pytest.mark.parametrize(
    ("voice", "message"),
    [({"reference": ""}, "voice.reference is not set"), ({"consent": " "}, "voice.consent is empty")],
)
def test_narrate_needs_a_reference_and_consent(project: Path, voice: dict[str, str], message: str) -> None:
    fake = Fake()
    result = pipeline.narrate(["example"], _settings(project, **voice), root=project, runner=fake)
    assert [p.code for p in result.problems] == ["bad-input"] and message in result.problems[0].message
    assert fake.commands == []


def test_narrate_checks_and_retakes_failing_scenes_with_another_seed(project: Path) -> None:
    fake = Fake(retakes=[[2], []])
    result = pipeline.narrate(["example"], _settings(project, language="en"), root=project, runner=fake)
    assert result.problems == []
    narrations = [c for c in fake.commands if c[1].endswith("narrate.py")]
    assert len(narrations) == 2
    assert "--scenes" not in narrations[0] and narrations[1][narrations[1].index("--scenes") + 1] == "2"
    assert [c[c.index("--seed") + 1] for c in narrations] == ["1", "2"]
    assert narrations[0][narrations[0].index("--ref") + 1] == str(project / "voice.wav")
    installs = [c for c in fake.commands if c[:3] == ["uv", "pip", "install"]]
    assert [Path(c[c.index("-r") + 1]).name for c in installs] == [
        "requirements-chatterbox.txt",
        "requirements-whisper.txt",
    ]
    mp3 = next(c for c in fake.commands if c[1].endswith("podcast.py"))
    assert mp3[mp3.index("--title") + 1] == "Example Handbook: trailer"
    assert mp3[mp3.index("--comment") + 1] == Settings().publish.disclosure
    out = project / "mediaforge-out" / "example-handbook"
    assert result.artifacts == [str(out.resolve() / "narration.wav"), str(out.resolve() / "narration.mp3")]


def test_narrate_warns_when_scenes_still_fail_after_every_attempt(project: Path) -> None:
    fake = Fake(retakes=[[2], [2], [2]])
    result = pipeline.narrate(["example"], _settings(project), root=project, runner=fake, mp3=False)
    assert [(p.code, p.severity.value) for p in result.problems] == [("retake", "warning")]
    assert len([c for c in fake.commands if c[1].endswith("narrate.py")]) == 3


def test_render_composes_renders_levels_and_cleans_up(project: Path) -> None:
    out = project / "mediaforge-out" / "example-handbook"
    out.mkdir(parents=True)
    (out / "narration.wav").write_bytes(b"RIFF")
    (out / "timings.json").write_text(json.dumps(TIMINGS), encoding="utf-8")
    fake = Fake()
    result = pipeline.render(["example"], _settings(project), root=project, runner=fake)
    assert result.problems == []
    assert fake.commands[0][1:] == ["ci", "--no-audit", "--no-fund"]
    hyperframes, loudness, poster = fake.commands[1:]
    assert hyperframes[1:3] == ["render", str(out / "project")]
    assert "loudnorm=I=-16.0:TP=-1.5:LRA=11.0" in loudness and loudness[-1] == str(out / "video.mp4")
    assert poster[poster.index("-ss") + 1] == "4.0"
    assert (out / "captions.vtt").is_file() and not (out / "render.mp4").exists()
    assert result.artifacts == [str(out / n) for n in ("video.mp4", "poster.jpg", "captions.vtt")]


def test_render_reports_the_failed_step(project: Path) -> None:
    out = project / "mediaforge-out" / "example-handbook"
    out.mkdir(parents=True)
    (out / "narration.wav").write_bytes(b"RIFF")
    (out / "timings.json").write_text(json.dumps(TIMINGS), encoding="utf-8")
    result = pipeline.render(["example"], _settings(project), root=project, runner=Fake(fail="loudnorm"))
    assert [(p.code, p.message) for p in result.problems] == [("render-failed", "example-handbook: ffmpeg failed")]


def test_only_stale_hyperframes_locks_are_removed(tmp_path: Path) -> None:
    old, fresh = tmp_path / ".chrome.install-1.lock", tmp_path / ".chrome-staging-2"
    old.write_text("")
    fresh.mkdir()
    (tmp_path / ".chrome-keep").write_text("")
    os.utime(old, (0, 0))
    assert pipeline.clear_stale_locks(tmp_path, now=1000.0) == [old.name]
    assert fresh.exists() and (tmp_path / ".chrome-keep").exists()


def test_cli_narrate_reads_the_project_settings(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (project / "mediaforge.toml").write_text('[sources]\nbooks = "books"\n', encoding="utf-8")
    code = cli.main(["narrate", "example", "--root", str(project), "--json"])
    report = json.loads(capsys.readouterr().out)
    assert code == 1 and report["problems"][0]["code"] == "bad-input"
    assert "voice.reference is not set" in report["problems"][0]["message"]
