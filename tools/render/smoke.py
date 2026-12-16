"""Render smoke test: a whole video from a synthetic narration, then ``mediaforge validate``.

No voice and no GPU: a test book with a two-scene approved script, a narration made of two tones
with FFmpeg, word times written as the check would write them. Then ``mediaforge podcast``,
``render`` and ``validate`` run for real (HyperFrames, headless Chrome, FFmpeg). CI runs it on
Linux; it works anywhere with Node.js, npm and FFmpeg::

    python tools/render/smoke.py [--keep DIR]

Exits with the first failing command's code. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = """---
book: smoke-handbook
subject:
  kind: overview
language: en
target_seconds: 9
status: approved
---

# Smoke Handbook: overview

## 1. Title

- layout: title

A first sentence.

## 2. Closing

- layout: closing
- screen: Cases @cases | Glossary

See the cases and the glossary.
"""

BOOK = """title: "Smoke Handbook"
catalog:
  summary: "A book that exists to test the render."
repository:
  url: "https://github.com/someone/handbook-smoke"
"""

SCENES = [(1, "Title", 0.0, 2.0, "A first sentence."), (2, "Closing", 2.85, 6.0, "See the cases and the glossary.")]
SETTINGS = '[sources]\nbooks = "books"\n\n[output]\nwidth = 640\nheight = 360\n'


def timings() -> dict[str, object]:
    scenes = []
    for number, title, start, end, text in SCENES:
        words = text.split()
        step = (end - start) / len(words)
        scenes.append(
            {
                "scene": number,
                "title": title,
                "start": start,
                "end": end,
                "sentences": [{"text": text, "start": start, "end": end}],
                "words": [
                    {"text": w, "start": round(start + i * step, 3), "end": round(start + (i + 0.9) * step, 3)}
                    for i, w in enumerate(words)
                ],
            }
        )
    return {"book": "smoke-handbook", "seconds": SCENES[-1][3], "scenes": scenes}


def run(command: list[str], cwd: Path) -> None:
    print("==", " ".join(command), flush=True)
    code = subprocess.run(command, cwd=cwd, check=False).returncode
    if code:
        raise SystemExit(code)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--keep", type=Path, help="build in this folder and keep it (default: a temporary one)")
    args = parser.parse_args()
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("ffmpeg not found")
    root = args.keep or Path(tempfile.mkdtemp(prefix="mediaforge-smoke-"))
    root.mkdir(parents=True, exist_ok=True)

    book = root / "books" / "handbook-smoke-architecture"
    (book / "video" / "overview").mkdir(parents=True, exist_ok=True)
    (book / "video" / "overview" / "script.md").write_text(SCRIPT, encoding="utf-8")
    (book / "book.yaml").write_text(BOOK, encoding="utf-8")
    git = shutil.which("git")
    if git:  # the manifest records the script's commit
        env = {**os.environ, "GIT_AUTHOR_NAME": "smoke", "GIT_AUTHOR_EMAIL": "smoke@example.invalid"}
        env |= {"GIT_COMMITTER_NAME": "smoke", "GIT_COMMITTER_EMAIL": "smoke@example.invalid"}
        for command in (["init", "-q"], ["add", "."], ["commit", "-q", "-m", "smoke"]):
            subprocess.run([git, *command], cwd=book, env=env, check=True)
    (root / "mediaforge.toml").write_text(SETTINGS, encoding="utf-8")

    out = root / "mediaforge-out" / "smoke-handbook" / "overview"
    out.mkdir(parents=True, exist_ok=True)
    tones = "sine=f=220:d=2[a];anullsrc=r=24000:cl=mono,atrim=0:0.85[s];sine=f=330:d=3.15[b];[a][s][b]concat=n=3:v=0:a=1,volume=0.3"
    run([ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-filter_complex", tones, "-ac", "1", "-ar", "24000", str(out / "narration.wav")], root)
    (out / "timings.json").write_text(json.dumps(timings(), indent=2) + "\n", encoding="utf-8")
    qa = {"retake": [], "scenes": [{"scene": number, "wer": 0.0} for number, *_ in SCENES]}
    (out / "qa.json").write_text(json.dumps(qa, indent=2) + "\n", encoding="utf-8")

    mediaforge = [sys.executable, "-m", "mediaforge"]
    for command in ("podcast", "render", "validate"):
        run([*mediaforge, command, "smoke", "--verbose"], root)
    print(f"OK: {out / 'video.mp4'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
