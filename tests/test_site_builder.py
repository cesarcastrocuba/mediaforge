"""MediaForge's own site builder (``docsite/``): every page builds and every link resolves."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    # The builder needs the CoreForge and DesignForge of requirements-site.txt (the site template).
    pytest.importorskip("coreforge.sitebuild")
    pytest.importorskip("designforge.quartosite")
    sys.path.insert(0, str(ROOT))
    try:
        from docsite import build
    finally:
        sys.path.remove(str(ROOT))
    out = tmp_path_factory.mktemp("docsite")
    build.build_site(out, log=lambda _: None)
    assert build.check_site(out) == []
    return out


def test_every_heading_of_the_getting_started_guide_is_on_a_page(site: Path) -> None:
    for page in ("get-started/install", "get-started/quickstart", "get-started/troubleshooting"):
        assert (site / f"{page}.qmd").is_file()
    assert (site / "guides" / "use-your-own-repository.qmd").is_file()


def test_the_generated_pages_come_from_the_package(site: Path) -> None:
    from mediaforge import config

    configuration = (site / "get-started" / "configuration.qmd").read_text(encoding="utf-8")
    for name in config.SECTIONS:
        assert f"`[{name}]`" in configuration
    commands = (site / "reference" / "commands.qmd").read_text(encoding="utf-8")
    for command in ("doctor", "build", "validate", "publish"):
        assert f"mediaforge {command}" in commands


def test_the_old_addresses_redirect(site: Path) -> None:
    for page in ("getting-started.html", "cli.html", "script-format.html", "media-lock.html"):
        assert "http-equiv" in (site / page).read_text(encoding="utf-8")
