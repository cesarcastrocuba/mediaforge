"""MediaForge settings (MF-DEC-013): nothing personal is written in the code.

Settings come, highest first, from command-line options, ``MEDIAFORGE_<SECTION>_<KEY>``
environment variables, the project's ``mediaforge.toml`` and the user's ``config.toml``
(``%APPDATA%\\mediaforge`` on Windows, ``$XDG_CONFIG_HOME/mediaforge`` or ``~/.config/mediaforge``
elsewhere). The values of the pilot are the defaults, so a project without a file renders the same.
"""

from __future__ import annotations

import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import Any

PROJECT_FILE = "mediaforge.toml"
ENV_PREFIX = "MEDIAFORGE_"
DISCLOSURE = "Narrated with an AI-generated voice of the author."


@dataclass(frozen=True)
class Sources:
    books: str = "."  # folder holding the book (and DocForge) repositories, or one repository


@dataclass(frozen=True)
class Voice:
    engine: str = "chatterbox"  # MF-DEC-010
    reference: str = ""  # the reference recording (WAV); never committed (MF-DEC-005)
    consent: str = ""  # whose voice it is and who allowed its use; required to narrate
    language: str = "en"
    seed: int = 1
    model_revision: str = "main"  # the commit of the model weights; pin it so the voice cannot drift


@dataclass(frozen=True)
class Output:
    folder: str = "mediaforge-out"
    cache: str = ""  # empty: the user's cache folder
    width: int = 1920  # MF-DEC-007
    height: int = 1080
    fps: int = 30
    intro: float = 1.2  # seconds of title before the narration
    outro: float = 1.5  # seconds the closing stays after the last word
    lead: float = 0.35  # seconds a scene appears before its first word
    poster_at: float = 4.0
    loudness: float = -16.0  # LUFS, video and podcast
    true_peak: float = -1.5  # dBTP
    loudness_range: float = 11.0
    aac_kbps: int = 160
    mp3_kbps: int = 96


@dataclass(frozen=True)
class Quality:
    max_wer: float = 0.05  # a scene above it is narrated again
    attempts: int = 3


@dataclass(frozen=True)
class Brand:
    theme: str = "handbook"  # a DesignForge theme


@dataclass(frozen=True)
class Publish:
    repository: str = ""  # owner/name of the release; empty: the book's own repository
    disclosure: str = DISCLOSURE  # always shown (MF-DEC-008, MF-DEC-013)
    youtube_channel: str = ""
    podcast_feed: str = ""


@dataclass(frozen=True)
class Settings:
    sources: Sources = field(default_factory=Sources)
    voice: Voice = field(default_factory=Voice)
    output: Output = field(default_factory=Output)
    quality: Quality = field(default_factory=Quality)
    brand: Brand = field(default_factory=Brand)
    publish: Publish = field(default_factory=Publish)


SECTIONS: dict[str, type] = {f.name: type(getattr(Settings(), f.name)) for f in fields(Settings)}


class ConfigError(ValueError):
    """A setting that is unknown, of the wrong type or not allowed."""


def user_file(environ: Mapping[str, str] | None = None) -> Path:
    env = os.environ if environ is None else environ
    if os.name == "nt" and env.get("APPDATA"):
        return Path(env["APPDATA"]) / "mediaforge" / "config.toml"
    base = env.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "mediaforge" / "config.toml"


def _coerce(value: Any, default: Any, where: str) -> Any:
    kind = type(default)
    if isinstance(value, str) and kind is not str:
        try:
            return kind(value)
        except ValueError as exc:
            raise ConfigError(f"{where}: {value!r} is not a {kind.__name__}") from exc
    if kind is float and isinstance(value, int) and not isinstance(value, bool):
        return float(value)
    if not isinstance(value, kind) or isinstance(value, bool) != isinstance(default, bool):
        raise ConfigError(f"{where}: expected a {kind.__name__}, got {value!r}")
    return value


def _apply(settings: Settings, values: Mapping[str, Any], origin: str, sources: dict[str, str]) -> Settings:
    for section, table in values.items():
        if section not in SECTIONS:
            raise ConfigError(f"{origin}: unknown section [{section}]")
        if not isinstance(table, Mapping):
            raise ConfigError(f"{origin}: [{section}] must be a table")
        current = getattr(settings, section)
        known = {f.name for f in fields(current)}
        changes = {}
        for key, value in table.items():
            if key not in known:
                raise ConfigError(f"{origin}: unknown setting {section}.{key}")
            changes[key] = _coerce(value, getattr(current, key), f"{origin}: {section}.{key}")
            sources[f"{section}.{key}"] = origin
        settings = replace(settings, **{section: replace(current, **changes)})
    return settings


def _from_env(environ: Mapping[str, str]) -> dict[str, dict[str, str]]:
    values: dict[str, dict[str, str]] = {}
    for name, value in environ.items():
        if not name.startswith(ENV_PREFIX):
            continue
        rest = name[len(ENV_PREFIX) :].lower()
        section = next((s for s in SECTIONS if rest.startswith(s + "_")), None)
        if section is None:
            continue  # other MEDIAFORGE_ variables are not settings
        values.setdefault(section, {})[rest[len(section) + 1 :]] = value
    return values


def _read(path: Path) -> dict[str, Any]:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path}: {exc}") from exc


def load(
    project: Path = Path("."),
    *,
    environ: Mapping[str, str] | None = None,
    overrides: Mapping[str, Mapping[str, Any]] | None = None,
    user: Path | None = None,
) -> tuple[Settings, dict[str, str]]:
    """The settings in force and, for each one that is not a default, where it came from."""

    env = os.environ if environ is None else environ
    sources: dict[str, str] = {}
    settings = Settings()
    user = user_file(env) if user is None else user
    if user.is_file():
        settings = _apply(settings, _read(user), str(user), sources)
    project_file = project / PROJECT_FILE
    if project_file.is_file():
        settings = _apply(settings, _read(project_file), str(project_file), sources)
    settings = _apply(settings, _from_env(env), "environment", sources)
    if overrides:
        settings = _apply(settings, overrides, "command line", sources)
    if not settings.publish.disclosure.strip():
        raise ConfigError("publish.disclosure cannot be empty: the AI-voice note is always shown")
    return settings, sources


def as_dict(settings: Settings) -> dict[str, dict[str, Any]]:
    return {
        name: {f.name: getattr(getattr(settings, name), f.name) for f in fields(getattr(settings, name))}
        for name in SECTIONS
    }


def _toml_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return repr(value)
    return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'


TEMPLATE_NOTES = {
    "sources": "Where the book and DocForge repositories are: one folder holding them, or one repository.",
    "voice": "The voice profile. reference: your WAV recording (keep it out of public repositories).\n"
    "# consent: who owns the voice and who allowed its use; MediaForge does not narrate without it.\n"
    "# model_revision: the commit of the model weights (metrics.json records the one used); pin it.",
    "output": "Paths, picture and sound. Loudness in LUFS, true peak in dBTP.",
    "quality": "A scene whose word error rate passes max_wer is narrated again, up to attempts times.",
    "brand": "The DesignForge theme of the scenes.",
    "publish": "Where publish uploads, and the AI-voice note shown with every video (cannot be empty).",
}


def template(settings: Settings | None = None) -> str:
    """A commented ``mediaforge.toml`` with every setting at its default (or the given value)."""

    values = as_dict(settings or Settings())
    lines = ["# MediaForge settings (MF-DEC-013). Options and MEDIAFORGE_<SECTION>_<KEY> override them.", ""]
    for section, table in values.items():
        lines += [f"# {TEMPLATE_NOTES[section]}", f"[{section}]"]
        lines += [f"{key} = {_toml_value(value)}" for key, value in table.items()]
        lines.append("")
    return "\n".join(lines)
