"""``mediaforge release``: ``coreforge.release.release_check`` with MediaForge's version files.

The ``release`` workflow runs the same check through CoreForge's ``reusable-release.yml`` and
creates the tag; this command answers the question locally before anyone asks the workflow.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from coreforge.release import release_check
from coreforge.result import Result

VERSION_FILES = ("pyproject.toml", "src/mediaforge/__init__.py")


def local_tags(root: Path) -> list[str]:
    """The tags the local clone knows; fetch tags first for an exact answer."""

    completed = subprocess.run(
        ["git", "-C", str(root), "tag", "--list"], capture_output=True, text=True, check=False, timeout=30
    )
    return completed.stdout.split() if completed.returncode == 0 else []


def release(version: str, root: Path, tags: list[str] | None = None) -> Result:
    result = release_check(
        version,
        root=root,
        version_files=VERSION_FILES,
        existing_tags=local_tags(root) if tags is None else tags,
        product="mediaforge",
    )
    result.command = "release"
    return result
