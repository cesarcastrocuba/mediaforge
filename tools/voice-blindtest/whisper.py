"""Transcribe each engine's passages with faster-whisper, for the error rate of the blind test.

Runs inside the whisper virtual environment::

    python whisper.py --out out
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

MODEL = "small.en"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--device", default="cuda", help="cuda or cpu")
    args = parser.parse_args()

    from faster_whisper import WhisperModel

    compute = "float16" if args.device == "cuda" else "int8"
    model = WhisperModel(MODEL, device=args.device, compute_type=compute)
    for engine_dir in sorted(p for p in args.out.iterdir() if p.is_dir() and p.name != "blind"):
        transcripts = {}
        for wav in sorted(engine_dir.glob("p*.wav")):
            segments, _ = model.transcribe(str(wav), language="en", beam_size=5)
            transcripts[wav.stem] = " ".join(segment.text.strip() for segment in segments)
        path = engine_dir / "transcripts.json"
        path.write_text(json.dumps({"model": MODEL, "transcripts": transcripts}, indent=2) + "\n", encoding="utf-8")
        print(f"{path}: {len(transcripts)} passage(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
