"""Label the engines' passages A/B at random, then reveal the scores (MF-DEC-003). Standard library only.

    python blindtest.py label --out out     # out/blind/p1-A.wav ... and out/scores.csv to fill in
    python blindtest.py reveal --out out    # after scoring: means per engine, error rate, GPU cost

Score each sample 1 to 5 for likeness (sounds like me), naturalness and pronunciation, without
opening ``out/.key.json``. Chatterbox wins a tie (MF-DEC-003).
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import shutil
from pathlib import Path

ENGINES = ("chatterbox", "qwen")
CRITERIA = ("likeness", "naturalness", "pronunciation")
HERE = Path(__file__).parent


def _words(text: str) -> list[str]:
    return re.sub(r"[^a-z0-9' ]+", " ", text.lower().replace("-", " ")).split()


def word_error_rate(reference: str, hypothesis: str) -> float:
    """Word-level Levenshtein distance divided by the reference length."""
    ref, hyp = _words(reference), _words(hypothesis)
    previous = list(range(len(hyp) + 1))
    for i, word in enumerate(ref, start=1):
        current = [i] + [0] * len(hyp)
        for j, other in enumerate(hyp, start=1):
            current[j] = min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (word != other))
        previous = current
    return previous[-1] / max(len(ref), 1)


def label(out: Path, seed: int | None) -> None:
    rng = random.Random(seed)
    passages = [p["id"] for p in json.loads((HERE / "texts.json").read_text(encoding="utf-8"))["passages"]]
    blind = out / "blind"
    if blind.exists():
        shutil.rmtree(blind)
    blind.mkdir(parents=True)
    key: dict[str, str] = {}
    rows = []
    for passage in passages:
        engines = list(ENGINES)
        rng.shuffle(engines)
        for letter, engine in zip("AB", engines, strict=True):
            source = out / engine / f"{passage}.wav"
            if not source.is_file():
                raise SystemExit(f"missing {source}: run engine.py for {engine} first")
            name = f"{passage}-{letter}"
            shutil.copyfile(source, blind / f"{name}.wav")
            key[name] = engine
            rows.append({"sample": name, **{c: "" for c in CRITERIA}, "notes": ""})
    (out / ".key.json").write_text(json.dumps(key, indent=2) + "\n", encoding="utf-8")
    with (out / "scores.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["sample", *CRITERIA, "notes"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} samples in {blind}; score them in {out / 'scores.csv'} (1 to 5).")


def reveal(out: Path) -> None:
    key = json.loads((out / ".key.json").read_text(encoding="utf-8"))
    texts = {p["id"]: p["text"] for p in json.loads((HERE / "texts.json").read_text(encoding="utf-8"))["passages"]}
    scores: dict[str, dict[str, list[float]]] = {e: {c: [] for c in CRITERIA} for e in ENGINES}
    with (out / "scores.csv").open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            for criterion in CRITERIA:
                value = (row.get(criterion) or "").strip()
                if not value:
                    raise SystemExit(f"{row['sample']}: {criterion} is not scored yet")
                scores[key[row["sample"]]][criterion].append(float(value))
    lines = [
        "| Engine | " + " | ".join(CRITERIA) + " | Mean | WER | s per audio min | Peak VRAM GiB |",
        "| --- |" + " --- |" * (len(CRITERIA) + 4),
    ]
    means = {}
    for engine in ENGINES:
        per = {c: sum(v) / len(v) for c, v in scores[engine].items()}
        means[engine] = sum(per.values()) / len(per)
        transcripts_file = out / engine / "transcripts.json"
        wer = "not run"
        if transcripts_file.is_file():
            found = json.loads(transcripts_file.read_text(encoding="utf-8"))["transcripts"]
            rates = [word_error_rate(texts[p], found.get(p, "")) for p in texts]
            wer = f"{100 * sum(rates) / len(rates):.1f}%"
        metrics = json.loads((out / engine / "metrics.json").read_text(encoding="utf-8"))
        lines.append(
            f"| {engine} | "
            + " | ".join(f"{per[c]:.2f}" for c in CRITERIA)
            + f" | {means[engine]:.2f} | {wer} | {metrics['seconds_per_audio_minute']} | {metrics['peak_vram_gib']} |"
        )
    winner = "chatterbox" if means["chatterbox"] >= means["qwen"] else "qwen"
    lines.append("")
    lines.append(f"Winner by mean score (Chatterbox wins a tie): **{winner}**.")
    report = "\n".join(lines) + "\n"
    (out / "result.md").write_text(report, encoding="utf-8")
    print(report)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("label", "reveal"))
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--seed", type=int, default=None, help="only for tests; leave unset")
    args = parser.parse_args()
    if args.command == "label":
        label(args.out, args.seed)
    else:
        reveal(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
