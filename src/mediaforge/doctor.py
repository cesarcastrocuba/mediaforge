"""``mediaforge doctor``: the tools this machine needs, probed with ``coreforge.doctor``.

The list holds only what the skeleton uses. The video engine, the voices, subtitles and the
hardware are Phase 1 decisions (one ADR each); each adds its requirements here once the Owner
decides it.
"""

from __future__ import annotations

from collections.abc import Callable

from coreforge.doctor import Requirement, run_doctor
from coreforge.result import Result

REQUIREMENTS: tuple[Requirement, ...] = (
    Requirement("git", "reads tags and commits for status and release"),
    Requirement("uv", "installs the locked environment", required=False),
    Requirement("coreforge", "the forge contract", kind="python"),
)


def doctor(
    requirements: tuple[Requirement, ...] = REQUIREMENTS,
    runner: Callable[[list[str]], str] | None = None,
) -> Result:
    if runner is None:
        return run_doctor("mediaforge", requirements)
    return run_doctor("mediaforge", requirements, runner=runner)
