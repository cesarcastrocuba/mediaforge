"""Check a narration: transcribe each scene with faster-whisper and compare it with the script.

Runs inside the whisper virtual environment, after ``narrate.py``::

    python check.py --out out/<book>

Writes ``qa.json``, puts each scene's words and sentences on the times Whisper heard them in
``timings.json`` (the script's words, Whisper's timings: MF-DEC-007) and cues ``captions.vtt`` on
those words; prints the word error rate per scene; a scene above ``--max-wer`` (5 % by
default) is listed for another take with ``narrate.py --scenes N --seed 2``. Exits 1 if any is.

Before scoring, the transcript is normalized so that writing differences are not counted as
speech errors: numbers in digits become words ("180" -> "one hundred eighty"), British spellings
become American on both sides, and two heard words that join into one script word ("code base")
are joined; "a hundred and eighty" and "one hundred eighty" count as the same words.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# The blind test's word error rate, reused rather than copied.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "voice-blindtest"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from blindtest import word_error_rate  # noqa: E402

from mediaforge import script as scriptmd  # noqa: E402

MODEL = "small.en"

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen \
seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
SCALES = ((1_000_000_000, "billion"), (1_000_000, "million"), (1000, "thousand"), (100, "hundred"))
# British spellings the scripts use and Whisper writes the American way.
SPELLING = {"practised": "practiced", "practise": "practice", "practising": "practicing", "licence": "license"}


def number_words(n: int) -> str:
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])
    for size, name in SCALES:
        if n >= size:
            head, rest = divmod(n, size)
            return f"{number_words(head)} {name}" + ("" if rest == 0 else " " + number_words(rest))
    raise AssertionError(n)


def _words(text: str) -> list[str]:
    words = re.sub(r"[^a-z0-9' ]+", " ", text.lower().replace("-", " ")).split()
    return [SPELLING.get(word, word) for word in words]


NUMBER_WORDS = set(ONES) | set(TENS[2:]) | {name for _, name in SCALES}


def _spoken_numbers(words: list[str]) -> list[str]:
    """Say numbers one way: "a hundred and eighty" and "one hundred eighty" become the same words."""
    out: list[str] = []
    for i, word in enumerate(words):
        following = words[i + 1] if i + 1 < len(words) else ""
        if word == "a" and following in {"hundred", "thousand", "million", "billion"}:
            out.append("one")
        elif word == "and" and out and out[-1] in NUMBER_WORDS and following in NUMBER_WORDS:
            continue
        else:
            out.append(word)
    return out


def normalize(expected: str, heard: str) -> tuple[str, str]:
    """Remove writing differences between the script and the transcript before scoring."""
    heard = re.sub(r"\d[\d,]*", lambda m: " " + number_words(int(m.group().replace(",", ""))) + " ", heard)
    ref, hyp = _spoken_numbers(_words(expected)), _spoken_numbers(_words(heard))
    joined = set(ref)
    merged: list[str] = []
    i = 0
    while i < len(hyp):
        pair = "".join(hyp[i : i + 2])
        if i + 1 < len(hyp) and pair in joined and hyp[i] not in joined:
            merged.append(pair)
            i += 2
        else:
            merged.append(hyp[i])
            i += 1
    return " ".join(ref), " ".join(merged)


def retime(scene: dict, heard: list[tuple[str, float, float]]) -> None:
    """The scene's words and sentences on Whisper's clock: the script's words, the heard times."""
    if not heard:
        return  # nothing heard: keep the estimated times (the word error rate flags the scene)
    sentences = [s["text"] for s in scene["sentences"]]
    words = scriptmd.align_words(" ".join(sentences).split(), heard)
    scene["words"] = [{"text": w, "start": round(a, 3), "end": round(b, 3)} for w, a, b in words]
    for sentence, (_, start, end) in zip(scene["sentences"], scriptmd.sentence_times(sentences, words), strict=True):
        sentence["start"], sentence["end"] = round(start, 3), round(end, 3)


def write_word_timings(out: Path, timings: dict) -> None:
    """timings.json with the heard times, and captions.vtt cued on words (MF-DEC-007)."""
    if not all("words" in scene for scene in timings["scenes"]):
        return
    (out / "timings.json").write_text(json.dumps(timings, indent=2) + "\n", encoding="utf-8")
    sentences = [s["text"] for scene in timings["scenes"] for s in scene["sentences"]]
    words = [(w["text"], w["start"], w["end"]) for scene in timings["scenes"] for w in scene["words"]]
    (out / "captions.vtt").write_text(scriptmd.webvtt_words(sentences, words), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True, help="the video's output folder (out/<book>/<video>)")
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
        segments = list(model.transcribe(str(wav), language="en", beam_size=5, word_timestamps=True)[0])
        heard = " ".join(segment.text.strip() for segment in segments)
        expected = " ".join(s["text"] for s in scene["sentences"])
        offset = float(scene["start"])
        spoken = [(w.word.strip(), offset + w.start, offset + w.end) for seg in segments for w in seg.words or []]
        retime(scene, spoken)
        wer = word_error_rate(*normalize(expected, heard))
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
    write_word_timings(args.out, timings)
    print(f"{timings['book']}: {timings['seconds']:.1f} s; retake: {retake or 'none'}")
    return 1 if retake else 0


if __name__ == "__main__":
    raise SystemExit(main())
