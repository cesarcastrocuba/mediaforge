"""``mediaforge doctor``: can this machine make videos? Tools probed with ``coreforge.doctor``,
then the voice profile and the tools folder checked against the settings (MF-DEC-013).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from coreforge.doctor import Requirement, run_doctor
from coreforge.result import Result, Severity

from .config import Settings

REQUIREMENTS: tuple[Requirement, ...] = (
    Requirement("git", "reads tags and commits for status and release"),
    Requirement("uv", "creates the narration environments (narrate)"),
    Requirement("ffmpeg", "loudness, poster and podcast MP3 (render, podcast)", version_args=("-version",)),
    Requirement("node", "runs HyperFrames (render)", minimum="22.19"),
    Requirement("npm", "installs the pinned HyperFrames (render)"),
    Requirement(
        "nvidia-smi", "an NVIDIA GPU makes narration fast (MF-DEC-004); without one it runs on the CPU", required=False
    ),
    Requirement(
        "dot", "Graphviz draws the book's figures in chapter videos (render)", required=False, version_args=("-V",)
    ),
    Requirement("coreforge", "the forge contract", kind="python"),
    Requirement("diagramforge", "draws and reveals the book's figures (render)", kind="python"),
)


def voice_problems(settings: Settings, root: Path, result: Result) -> None:
    """Warnings, not errors: a machine can render without narrating."""
    voice = settings.voice
    if not voice.reference:
        result.add("no-voice", "voice.reference is not set: narrate needs your reference recording", Severity.WARNING)
        return
    path = Path(voice.reference)
    path = path if path.is_absolute() else root / path
    if not path.is_file():
        result.add("no-voice", f"voice.reference {path} does not exist", Severity.WARNING, file=str(path))
    if not voice.consent.strip():
        result.add("no-consent", "voice.consent is empty: MediaForge does not narrate without it", Severity.WARNING)


def doctor(
    requirements: tuple[Requirement, ...] = REQUIREMENTS,
    runner: Callable[[list[str]], str] | None = None,
    *,
    settings: Settings | None = None,
    root: Path = Path("."),
    tools: Path | None = None,
) -> Result:
    result = (
        run_doctor("mediaforge", requirements)
        if runner is None
        else run_doctor("mediaforge", requirements, runner=runner)
    )
    if settings is not None:
        voice_problems(settings, root, result)
    if tools is not None and not (tools / "narrate" / "narrate.py").is_file():
        result.add(
            "no-tools",
            f"{tools} has no narrate and render tools: run from a MediaForge checkout or set MEDIAFORGE_TOOLS",
        )
    return result
