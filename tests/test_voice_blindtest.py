"""The blind-test tool labels samples without leaking the engine and scores them reproducibly."""

from __future__ import annotations

import csv
import importlib.util
import json
import wave
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / "tools" / "voice-blindtest"


def _load():
    spec = importlib.util.spec_from_file_location("blindtest", TOOL / "blindtest.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


blindtest = _load()


def _silence(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(24_000)
        handle.writeframes(b"\0\0" * 240)


def test_word_error_rate_counts_substitutions_deletions_and_insertions():
    assert blindtest.word_error_rate("a b c d", "a b c d") == 0
    assert blindtest.word_error_rate("a b c d", "a x c") == 0.5
    assert blindtest.word_error_rate("Well-known, isn't it?", "well known isn't it") == 0


def test_label_hides_the_engine_and_reveal_picks_the_winner(tmp_path):
    passages = [p["id"] for p in json.loads((TOOL / "texts.json").read_text())["passages"]]
    for engine in blindtest.ENGINES:
        for passage in passages:
            _silence(tmp_path / engine / f"{passage}.wav")
        (tmp_path / engine / "metrics.json").write_text(json.dumps({"seconds_per_audio_minute": 1, "peak_vram_gib": 1}))

    blindtest.label(tmp_path, seed=3)
    key = json.loads((tmp_path / ".key.json").read_text())
    assert sorted(p.name for p in (tmp_path / "blind").iterdir()) == sorted(f"{name}.wav" for name in key)
    assert all("chatterbox" not in name and "qwen" not in name for name in key)
    for passage in passages:
        assert {key[f"{passage}-A"], key[f"{passage}-B"]} == set(blindtest.ENGINES)

    with (tmp_path / "scores.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        good = key[row["sample"]] == "qwen"
        row.update(likeness="5" if good else "2", naturalness="4", pronunciation="4")
    with (tmp_path / "scores.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    blindtest.reveal(tmp_path)
    assert "**qwen**" in (tmp_path / "result.md").read_text()


def test_reveal_refuses_unscored_samples(tmp_path):
    for engine in blindtest.ENGINES:
        for passage in ("p1", "p2", "p3"):
            _silence(tmp_path / engine / f"{passage}.wav")
    blindtest.label(tmp_path, seed=1)
    with pytest.raises(SystemExit, match="not scored"):
        blindtest.reveal(tmp_path)
