"""``mediaforge status``: which forge releases this repository pins, which are installed, whether
a newer release is out, and the state of the videos.

Pins are read with ``coreforge.pins`` from the files that name them; newer releases come from
``git ls-remote`` unless ``offline``. Videos are listed under ``data["videos"]`` once the pipeline
exists (Phase 2).
"""

from __future__ import annotations

import importlib.metadata
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from coreforge.pins import Pin, check_pins, find_pins, latest_tag
from coreforge.result import Result, Severity

from . import __version__

FORGES = ("cesarcastrocuba/coreforge", "cesarcastrocuba/designforge", "cesarcastrocuba/diagramforge")
PIN_FILES = ("pyproject.toml", "requirements-site.txt")
LatestTag = Callable[[str], tuple[str, str] | None]


def pin_files(root: Path) -> list[Path]:
    files = [root / name for name in PIN_FILES if (root / name).is_file()]
    workflows = root / ".github" / "workflows"
    if workflows.is_dir():
        files.extend(sorted(workflows.glob("*.yml")))
    return files


def read_pins(root: Path) -> list[Pin]:
    pins: list[Pin] = []
    for path in pin_files(root):
        name = path.relative_to(root).as_posix()
        # coreforge 0.7.0 keeps the closing quote of a TOML string in the ref; drop it until a
        # CoreForge release stops the ref at a quote.
        pins.extend(
            replace(pin, ref=pin.ref.rstrip("\"',")) for pin in find_pins(name, path.read_text("utf-8"), FORGES)
        )
    return pins


def _installed(distribution: str) -> str | None:
    try:
        return importlib.metadata.version(distribution)
    except importlib.metadata.PackageNotFoundError:
        return None


def _latest(repo: str) -> tuple[str, str] | None:
    return latest_tag(f"https://github.com/{repo}")


def status(root: Path, *, offline: bool = False, latest: LatestTag = _latest) -> Result:
    pins = read_pins(root)
    result = check_pins(pins, "mediaforge")
    result.command = "status"
    result.data["version"] = __version__
    result.data["installed"] = {name: _installed(name) for name in ("coreforge", "designforge", "diagramforge")}
    newest: dict[str, str] = {}
    if not offline:
        for repo in sorted({pin.repo for pin in pins}):
            try:
                found = latest(repo)
            except Exception as exc:  # a remote that cannot answer is reported, not fatal
                result.add("remote-unreachable", f"{repo}: {exc}", Severity.WARNING, ids=[repo])
                continue
            if found is not None:
                newest[repo] = found[0]
        for pin in pins:
            tag = newest.get(pin.repo)
            if pin.tag and tag and tag != pin.tag:
                result.add(
                    "pin-outdated",
                    f"{pin.repo} is pinned at {pin.tag}; {tag} is released",
                    Severity.INFO,
                    file=pin.file,
                    line=pin.line,
                    ids=[pin.repo],
                )
    result.data["latest"] = newest
    result.data["videos"] = []
    return result
