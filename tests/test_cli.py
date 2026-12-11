from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from coreforge.doctor import Requirement

from mediaforge import __version__, cli
from mediaforge.doctor import doctor
from mediaforge.release import release
from mediaforge.status import read_pins, status

ROOT = Path(__file__).resolve().parents[1]
SHA = "c898c25f87892e173887d4ed7a19f19de2e39892"


def test_version_files_agree() -> None:
    assert f'version = "{__version__}"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")


def test_doctor_reports_missing_required_tool() -> None:
    result = doctor((Requirement("surely-not-a-real-tool-mf", "test"),))
    assert not result.ok
    assert [p.code for p in result.problems] == ["missing-required"]
    assert result.data["tools"]["python"]["found"] is True


def test_doctor_cli_json(capsys: pytest.CaptureFixture[str]) -> None:
    code = cli.main(["doctor", "--json"])
    document = json.loads(capsys.readouterr().out)
    assert document["command"] == "doctor"
    assert document["product"] == "mediaforge"
    assert code in (0, 1)


def _repo(tmp_path: Path, version: str = "0.1.0", changelog: str = "") -> Path:
    (tmp_path / "src" / "mediaforge").mkdir(parents=True)
    (tmp_path / "pyproject.toml").write_text(
        f'[project]\nname = "mediaforge"\nversion = "{version}"\n'
        f'dependencies = [\n  "coreforge @ git+https://github.com/cesarcastrocuba/coreforge@{SHA}", # v0.7.0\n]\n',
        encoding="utf-8",
    )
    (tmp_path / "src" / "mediaforge" / "__init__.py").write_text(f'__version__ = "{version}"\n', encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text(
        changelog or f"# Changelog\n\n## [{version}]\n\n- First.\n", encoding="utf-8"
    )
    return tmp_path


def test_release_ready(tmp_path: Path) -> None:
    result = release("0.1.0", _repo(tmp_path), tags=[])
    assert result.ok, result.problems
    assert result.command == "release"
    assert result.data["tag"] == "v0.1.0"
    assert "First." in result.data["notes"]


def test_release_rejects_taken_tag_and_mismatch(tmp_path: Path) -> None:
    result = release("0.2.0", _repo(tmp_path), tags=["v0.2.0"])
    codes = sorted(p.code for p in result.problems)
    assert "tag-exists" in codes
    assert "version-mismatch" in codes
    assert "changelog-section-missing" in codes


def test_release_cli_writes_notes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _repo(tmp_path)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    notes = tmp_path / "notes.md"
    code = cli.main(["release", "0.1.0", "--root", str(root), "--notes", str(notes), "--json"])
    assert code == 0, capsys.readouterr().out
    assert "First." in notes.read_text(encoding="utf-8")


def test_status_offline(tmp_path: Path) -> None:
    result = status(_repo(tmp_path), offline=True)
    assert result.ok
    assert result.command == "status"
    assert result.data["videos"] == []
    assert [p["repo"] for p in result.data["pins"]] == ["cesarcastrocuba/coreforge"]


def test_status_reports_newer_release(tmp_path: Path) -> None:
    result = status(_repo(tmp_path), latest=lambda repo: ("v0.8.0", "0" * 40))
    assert result.ok
    assert [p.code for p in result.problems] == ["pin-outdated"]
    assert result.data["latest"] == {"cesarcastrocuba/coreforge": "v0.8.0"}


def test_status_unreachable_remote_is_a_warning(tmp_path: Path) -> None:
    def broken(repo: str) -> tuple[str, str] | None:
        raise OSError("offline")

    result = status(_repo(tmp_path), latest=broken)
    assert result.ok
    assert [p.code for p in result.problems] == ["remote-unreachable"]


def test_status_flags_branch_pin(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "requirements-site.txt").write_text(
        "designforge @ git+https://github.com/cesarcastrocuba/designforge@main\n", encoding="utf-8"
    )
    result = status(root, offline=True)
    assert not result.ok
    assert [p.code for p in result.problems] == ["pin-not-exact"]


def test_this_repository_pins_are_exact() -> None:
    pins = read_pins(ROOT)
    assert pins, "expected the coreforge pins of this repository"
    assert all(pin.exact and pin.tag for pin in pins), [p for p in pins if not (p.exact and p.tag)]
