"""Check a narration: transcribe each scene with faster-whisper and compare it with the script.

Runs inside the whisper virtual environment, after ``narrate.py``::

    python check.py --out out/<book>

Writes ``qa.json`` and prints the word error rate per scene; a scene above ``--max-wer`` (5 % by
default) is listed for another take with ``narrate.py --scenes N --seed 2``. Exits 1 if any is.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# The blind test's word error rate, reused rather than copied.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "voice-blindtest"))
from blindtest import word_error_rate  # noqa: E402

MODEL = "small.en"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True, help="the book's output folder (out/<book>)")
    parser.add_argument("--device", default="cpu", help="cuda or cpu")
    parser.add_argument("--max-wer", type=float, default=0.05)
    args = parser.parse_args()

    from faster_whisper import WhisperModel

    timings = json.loads((args.out / "timings.json").read_text(encoding="utf-8"))
    compute = "float16" if args.device == "cuda" else "int8"
    model = WhisperModel(MODEL, device=args.device, compute_type=compute)
    scenes = []
    for scene in timings["scenes"]:
        wav = args.out / f"scene-{scene['scene']:02d}.wav"
        segments, _ = model.transcribe(str(wav), language="en", beam_size=5)
        heard = " ".join(segment.text.strip() for segment in segments)
        expected = " ".join(s["text"] for s in scene["sentences"])
        wer = word_error_rate(expected, heard)
        scenes.append({"scene": scene["scene"], "wer": round(wer, 4), "heard": heard})
        print(f"scene {scene['scene']:2d}  WER {wer:6.1%}  {'RETAKE' if wer > args.max_wer else 'ok'}")
    retake = [s["scene"] for s in scenes if s["wer"] > args.max_wer]
    report = {
        "model": MODEL,
        "max_wer": args.max_wer,
        "seconds": timings["seconds"],
        "retake": retake,
        "scenes": scenes,
    }
    (args.out / "qa.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{timings['book']}: {timings['seconds']:.1f} s; retake: {retake or 'none'}")
    return 1 if retake else 0


if __name__ == "__main__":
    raise SystemExit(main())
