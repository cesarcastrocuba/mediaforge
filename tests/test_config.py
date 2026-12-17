"""MediaForge settings (MF-DEC-013): defaults, files, environment and command line."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest

from mediaforge import cli
from mediaforge.config import PROJECT_FILE, ConfigError, Settings, load, template


def test_defaults_are_the_pilot_values(tmp_path: Path):
    settings, sources = load(tmp_path, environ={}, user=tmp_path / "none.toml")
    assert settings == Settings()
    assert (settings.output.width, settings.output.fps, settings.output.intro) == (1920, 30, 1.2)
    assert settings.output.loudness == -16.0 and settings.quality.max_wer == 0.05
    assert settings.voice.reference == "" and sources == {}


def test_later_sources_win(tmp_path: Path):
    user = tmp_path / "user.toml"
    user.write_text('[voice]\nreference = "/home/me/voice.wav"\nseed = 4\n', encoding="utf-8")
    (tmp_path / PROJECT_FILE).write_text("[voice]\nseed = 7\n[output]\nfps = 25\n", encoding="utf-8")
    environ = {"MEDIAFORGE_OUTPUT_FPS": "24", "MEDIAFORGE_HOME": "ignored"}
    settings, sources = load(tmp_path, environ=environ, user=user, overrides={"voice": {"seed": 9}})
    assert settings.voice.reference == "/home/me/voice.wav" and sources["voice.reference"] == str(user)
    assert settings.voice.seed == 9 and sources["voice.seed"] == "command line"
    assert settings.output.fps == 24 and sources["output.fps"] == "environment"
    assert isinstance(settings.output.intro, float)


@pytest.mark.parametrize(
    "text",
    [
        "[colour]\nx = 1\n",
        "[voice]\nvoice = 'x'\n",
        "[output]\nfps = 'fast'\n",
        "[publish]\ndisclosure = ' '\n",
        "[sources]\nkind = 'folder'\n",
    ],
)
def test_bad_settings_are_refused(tmp_path: Path, text: str):
    (tmp_path / PROJECT_FILE).write_text(text, encoding="utf-8")
    with pytest.raises(ConfigError):
        load(tmp_path, environ={}, user=tmp_path / "none.toml")


def test_template_parses_back_to_the_defaults(tmp_path: Path):
    (tmp_path / PROJECT_FILE).write_text(template(), encoding="utf-8")
    assert tomllib.loads(template())["voice"]["consent"] == ""
    settings, _ = load(tmp_path, environ={}, user=tmp_path / "none.toml")
    assert settings == Settings()


def test_init_and_config_commands(tmp_path: Path, capsys, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    monkeypatch.delenv("APPDATA", raising=False)
    assert cli.main(["init", "--root", str(tmp_path)]) == 0
    assert (tmp_path / PROJECT_FILE).is_file()
    assert cli.main(["init", "--root", str(tmp_path)]) == 1  # no overwrite without --force
    capsys.readouterr()
    monkeypatch.setenv("MEDIAFORGE_VOICE_REFERENCE", "voice.wav")
    assert cli.main(["config", "--root", str(tmp_path), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["data"]["settings"]["voice"]["reference"] == "voice.wav"
    assert data["data"]["sources"]["voice.reference"] == "environment"
    assert any(p["code"] == "no-consent" for p in data["problems"])


def test_figure_effects_is_a_switch_from_toml_or_environment() -> None:
    from mediaforge.config import _coerce

    assert _coerce("false", True, "MEDIAFORGE_OUTPUT_FIGURE_EFFECTS") is False
    assert _coerce("On", True, "x") is True
    assert _coerce(False, True, "x") is False
    with pytest.raises(ConfigError):
        _coerce("maybe", True, "x")
