"""Narrate a video script with the Owner's cloned voice (Chatterbox Multilingual, MF-DEC-010).

Runs inside the Chatterbox virtual environment, on the Owner's GPU (MF-DEC-004)::

    python narrate.py --script <book>/video/overview/script.md --ref <recordings>/en-02.wav --out out/<book>/overview

Sentences are generated in takes of one to a few sentences (short enough that the model does not
repeat or cut, long enough to keep its intonation across sentences). Each take keeps its breath
and the decay of its last word, is levelled and faded at the edges, and takes are joined with
pauses that follow the punctuation and vary slightly. Writes, under ``out/<book>/``:

- ``scene-NN.wav`` per scene and ``narration.wav`` (all scenes, 24 kHz mono, PerTh watermarked);
- ``timings.json``: start and end of every scene and sentence in ``narration.wav`` (inside a
  take, sentence times are shared in proportion to length);
- ``captions.vtt``: WebVTT cues from the script text and those timings;
- ``metrics.json``: GPU, seconds of GPU time per minute of audio, peak VRAM.

``--scenes 3,5`` regenerates only those scenes (``--seed`` changes the take) and rebuilds the
joined files from the scene files already there. The reference recording is read in place and
nothing here is committed (MF-DEC-005).
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

# The script reader is the package's (standard library only), imported from the checkout because
# this tool runs in the voice environment, where MediaForge itself is not installed.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from mediaforge import script as scriptmd  # noqa: E402

# What ChatterboxMultilingualTTS.from_pretrained downloads in chatterbox-tts 0.1.7.
WEIGHTS = (
    "ve.pt",
    "t3_mtl23ls_v2.safetensors",
    "s3gen.pt",
    "grapheme_mtl_merged_expanded_v1.json",
    "conds.pt",
    "Cangjie5_TC.json",
)

TAKE_CHARS = 220  # sentences are grouped into takes of up to this many characters
PAUSE = {".": 0.42, "?": 0.50, "!": 0.45}  # seconds of silence after a take, by its last mark
JITTER = 0.06  # +/- seconds added to each pause, from the seed, so joins do not tick like a metronome
SCENE_PAUSE = 0.85  # silence between scenes
FLOOR_DB = -48.0  # below the take's peak by this much counts as silence when trimming
HEAD, TAIL = 0.08, 0.12  # seconds kept before the first and after the last sound of the speech
FRAME = 0.01  # seconds per level frame when finding the speech
GAP = 0.03  # silence that separates two sounds
# A sound at either end of a take that is this short, this far below the loudest frame and sounds
# like noise rather than voice is a stray noise of the model (a breath or mouth click after the last
# word). Measured on the Owner's takes: such noises centre at 2.5 to 3.3 kHz with a spectral
# flatness of 0.16 to 0.25, while a quiet final syllable ("-ten" of "forgotten") centres near
# 660 Hz with a flatness of 0.024.
STRAY_SECONDS, STRAY_BELOW_DB = 0.25, 15.0
NOISE_FLATNESS, NOISE_CENTROID_HZ = 0.08, 1500.0
# Even a voiced-sounding short sound this far below the loudest frame is no word ("-ten" of
# "forgotten" was 19 dB below; the faint leftovers at joins were 32 to 50 dB below).
FAINT_BELOW_DB = 28.0
# A breath after the last word can be as loud as speech and longer than STRAY_SECONDS (the chapter 1
# video: 0.35 s at -20.5 dB RMS, 0.5 s of silence after the word). A noise-like sound at the end of a
# take, after at least BREATH_GAP of silence and no longer than BREATH_SECONDS, is such a breath,
# however loud: a final word or syllable follows its word without a pause that long.
BREATH_GAP, BREATH_SECONDS = 0.3, 0.6
# A sound this short after (or before) BREATH_GAP of silence is a mouth click, however loud and
# however voiced it sounds: no word is that short. The chapter 4 video kept one, 0.05 s long, 15 dB
# below the peak and tonal (centroid 960 Hz, flatness 0.00), 0.58 s after the last word of a take,
# and it was heard at the join. A card-format chapter 2 kept a louder one, 0.11 s long and peaking at
# -5 dBFS (centroid 1.3 kHz, flatness 0.02), 0.37 s after "Think about it.": it was heard as the voice
# fading out and coming back before the answer. A final word that long pause parts from the rest,
# such as "it" alone, lasts 0.2 s or more.
CLICK_SECONDS = 0.15
FADE_IN, FADE_OUT = 0.012, 0.08  # raised-cosine fades at the take's edges
TARGET_RMS_DB = -20.0  # each take's speech level is brought towards this, by at most MAX_GAIN_DB
MAX_GAIN_DB = 4.0
# A take far shorter or longer than its text was cut or ran on (the model's early stop or repetition):
# it is generated again with another seed, up to ATTEMPTS times in all.
SECONDS_PER_CHAR = (0.035, 0.16)
ATTEMPTS = 3


def plausible(text: str, seconds: float) -> bool:
    low, high = SECONDS_PER_CHAR
    return low * len(text) <= seconds <= high * len(text)


def speech_span(levels: list[float], noisy: Callable[[int, int], bool] = lambda start, end: True) -> tuple[int, int]:
    """First and past-the-end frame of the speech in a take, given each frame's level in dB.

    Frames above the floor form sounds, split by gaps of at least ``GAP``; short, quiet sounds at
    either end that ``noisy(start, end)`` finds noise-like are stray noises and are left out, and so
    is a noise-like sound after the last word that follows a long silence (a breath), however loud,
    and a very short sound that long silence parts from the words (a mouth click), however it sounds.
    """
    peak = max(levels)
    gap = max(1, round(GAP / FRAME))
    sounds: list[list[int]] = []
    quiet = gap
    for i, level in enumerate(levels):
        if level > peak + FLOOR_DB:
            if quiet >= gap or not sounds:
                sounds.append([i, i + 1])
            else:
                sounds[-1][1] = i + 1
            quiet = 0
        else:
            quiet += 1

    def stray(sound: list[int]) -> bool:
        start, end = sound
        short = (end - start) * FRAME <= STRAY_SECONDS
        loudest = max(levels[start:end])
        if not short or loudest >= peak - STRAY_BELOW_DB:
            return False
        return loudest < peak - FAINT_BELOW_DB or noisy(start, end)

    def breath(sound: list[int], before: list[list[int]]) -> bool:
        # The silence is measured from the last word: faint leftovers in between do not count.
        words = [b for b in before if max(levels[b[0] : b[1]]) >= peak - FAINT_BELOW_DB]
        if not words:
            return False
        start, end = sound
        apart = (start - words[-1][1]) * FRAME >= BREATH_GAP
        return apart and (end - start) * FRAME <= BREATH_SECONDS and noisy(start, end)

    def click(sound: list[int], word: list[int] | None) -> bool:
        start, end = sound
        if word is None or (end - start) * FRAME > CLICK_SECONDS:
            return False
        apart = (start - word[1]) if word[1] <= start else (word[0] - end)
        return apart * FRAME >= BREATH_GAP

    def last_word(before: list[list[int]]) -> list[int] | None:
        words = [b for b in before if max(levels[b[0] : b[1]]) >= peak - FAINT_BELOW_DB]
        return words[-1] if words else None

    def first_word(after: list[list[int]]) -> list[int] | None:
        words = [b for b in after if max(levels[b[0] : b[1]]) >= peak - FAINT_BELOW_DB]
        return words[0] if words else None

    while len(sounds) > 1 and (
        stray(sounds[-1]) or breath(sounds[-1], sounds[:-1]) or click(sounds[-1], last_word(sounds[:-1]))
    ):
        sounds.pop()
    while len(sounds) > 1 and (stray(sounds[0]) or click(sounds[0], first_word(sounds[1:]))):
        sounds.pop(0)
    return sounds[0][0], sounds[-1][1]


def trim(samples: Any, rate: int) -> Any:
    """Keep the speech, its breath in and the decay of its last word; drop silence and stray noises."""
    import numpy as np

    size = int(FRAME * rate)
    count = samples.size // size
    if count == 0 or not np.any(samples):
        return samples[:0]
    frames = samples[: count * size].reshape(count, size)
    levels = (10 * np.log10(np.mean(frames.astype("float64") ** 2, axis=1) + 1e-12)).tolist()

    def noisy(start: int, end: int) -> bool:
        """Breath and clicks: energy high in the spectrum or spread flat, unlike a voiced syllable."""
        chunk = samples[start * size : end * size].astype("float64") * np.hanning((end - start) * size)
        power = np.abs(np.fft.rfft(chunk)) ** 2 + 1e-20
        freqs = np.fft.rfftfreq(chunk.size, 1 / rate)
        flatness = float(np.exp(np.mean(np.log(power))) / np.mean(power))
        centroid = float(np.sum(freqs * power) / np.sum(power))
        return flatness > NOISE_FLATNESS or centroid > NOISE_CENTROID_HZ

    first, last = speech_span(levels, noisy)
    # Never reach back into a stray noise before the speech or on into one after it.
    head = max(first * size - int(HEAD * rate), 0)
    tail = min(last * size + int(TAIL * rate), samples.size)
    quiet = np.asarray(levels) <= max(levels) + FLOOR_DB
    before = np.flatnonzero(~quiet[:first])
    after = np.flatnonzero(~quiet[last:])
    if before.size:
        head = max(head, (before[-1] + 1) * size)
    if after.size:
        tail = min(tail, (last + after[0]) * size)
    return samples[head:tail]


def shape(samples: Any, rate: int) -> Any:
    """Level the take and fade its edges, so joins carry no click or jump in loudness."""
    import numpy as np

    samples = samples.astype("float32", copy=True)
    voiced = samples[np.abs(samples) > np.max(np.abs(samples)) * 0.05]
    if voiced.size:
        rms_db = 20 * np.log10(float(np.sqrt(np.mean(voiced**2))) + 1e-9)
        gain_db = float(np.clip(TARGET_RMS_DB - rms_db, -MAX_GAIN_DB, MAX_GAIN_DB))
        samples *= 10 ** (gain_db / 20)
    for seconds, edge in ((FADE_IN, slice(None, None)), (FADE_OUT, slice(None, None, -1))):
        n = min(int(seconds * rate), samples.size // 2)
        ramp = (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n))).astype("float32")
        samples[edge][:n] *= ramp
    return np.clip(samples, -0.99, 0.99)


def _silence(seconds: float, rate: int) -> Any:
    import numpy as np

    return np.zeros(int(round(seconds * rate)), dtype="float32")


def _write(path: Path, samples: Any, rate: int) -> None:
    import soundfile as sf

    sf.write(str(path), samples, rate, subtype="PCM_16")


def narrate_scene(
    model: Any, scene: scriptmd.Scene, seed: int, language: str = "en"
) -> tuple[Any, list[dict[str, Any]]]:
    """Generate the scene in takes of whole sentences; sentence times inside a take are estimated."""
    import random

    import numpy as np
    import torch

    rng = random.Random(seed * 1000 + scene.number)
    parts: list[Any] = []
    sentences: list[dict[str, Any]] = []
    at = 0.0
    takes = scriptmd.takes(scene.sentences(), TAKE_CHARS)
    for index, take in enumerate(takes):
        text = " ".join(take)
        for attempt in range(ATTEMPTS):
            torch.manual_seed(seed * 1000 + scene.number * 100 + index + attempt * 10_000_000)
            wav = model.generate(text, language_id=language)
            audio = shape(trim(np.asarray(wav.cpu().numpy(), dtype="float32").squeeze(), model.sr), model.sr)
            length = audio.shape[-1] / model.sr
            if plausible(text, length):
                break
            print(f"  take {index + 1}: {length:.2f} s for {len(text)} characters, generating it again")
        for text, start, end in scriptmd.share(take, at, at + length):
            sentences.append({"text": text, "start": round(start, 3), "end": round(end, 3)})
        parts.append(audio)
        at += length
        if index + 1 < len(takes):
            pause = PAUSE.get(take[-1][-1], PAUSE["."]) + rng.uniform(-JITTER, JITTER)
            parts.append(_silence(pause, model.sr))
            at += pause
    return np.concatenate(parts), sentences


def assemble(out: Path, script: scriptmd.Script, rate: int) -> list[dict[str, Any]]:
    """Join the scene files into narration.wav and return the timeline of scenes and sentences."""
    import numpy as np
    import soundfile as sf

    scene_times = json.loads((out / "scenes.json").read_text(encoding="utf-8"))
    parts: list[Any] = []
    timeline: list[dict[str, Any]] = []
    at = 0.0
    for scene in script.scenes:
        name = f"scene-{scene.number:02d}"
        audio, file_rate = sf.read(str(out / f"{name}.wav"), dtype="float32")
        if file_rate != rate:
            raise SystemExit(f"{name}.wav is {file_rate} Hz, expected {rate}")
        if parts:
            parts.append(_silence(SCENE_PAUSE, rate))
            at += SCENE_PAUSE
        length = audio.shape[-1] / rate
        timeline.append(
            {
                "scene": scene.number,
                "title": scene.title,
                "start": round(at, 3),
                "end": round(at + length, 3),
                "sentences": [
                    {"text": s["text"], "start": round(at + s["start"], 3), "end": round(at + s["end"], 3)}
                    for s in scene_times[name]
                ],
            }
        )
        parts.append(audio)
        at += length
    _write(out / "narration.wav", np.concatenate(parts), rate)
    return timeline


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--script", type=Path, required=True, help="video script (script.md)")
    parser.add_argument("--ref", type=Path, required=True, help="reference recording (WAV)")
    parser.add_argument("--out", type=Path, required=True, help="the video's output folder")
    parser.add_argument("--scenes", default="", help="comma-separated scene numbers to regenerate (default: all)")
    parser.add_argument("--seed", type=int, default=1, help="change it for another take of the same text")
    parser.add_argument("--revision", default="main", help="the model repository commit to load (default: main)")
    parser.add_argument("--language", default="en", help="the language of the script, as Chatterbox names it")
    parser.add_argument("--allow-draft", action="store_true", help="narrate a script that is not approved yet")
    args = parser.parse_args()

    script = scriptmd.parse(args.script.read_text(encoding="utf-8"))
    if script.meta.get("status") != "approved" and not args.allow_draft:
        raise SystemExit(f"{args.script} is not approved (status: {script.meta.get('status')})")
    book = script.meta.get("book") or args.script.parents[2].name
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    wanted = {int(n) for n in args.scenes.split(",") if n.strip()} or {s.number for s in script.scenes}

    import torch
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS

    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    if device == "cpu":
        print("WARNING: no CUDA GPU found; this will be very slow.")
    else:
        torch.cuda.reset_peak_memory_stats()
    started = time.perf_counter()
    from chatterbox.mtl_tts import REPO_ID
    from huggingface_hub import snapshot_download

    # The weights at a fixed revision of the model repository (voice.model_revision), so a later
    # upload cannot change the voice; the folder name of the snapshot is the commit actually used.
    weights = Path(
        snapshot_download(repo_id=REPO_ID, repo_type="model", revision=args.revision, allow_patterns=list(WEIGHTS))
    )
    model = ChatterboxMultilingualTTS.from_local(weights, device)
    model.prepare_conditionals(str(args.ref))

    scenes_path = out / "scenes.json"
    scene_times: dict[str, Any] = json.loads(scenes_path.read_text(encoding="utf-8")) if scenes_path.exists() else {}
    generated = 0.0
    for scene in script.scenes:
        if scene.number not in wanted:
            continue
        name = f"scene-{scene.number:02d}"
        print(f"{book} {name}: {scene.title}")
        audio, sentences = narrate_scene(model, scene, args.seed, args.language)
        _write(out / f"{name}.wav", audio, model.sr)
        scene_times[name] = sentences
        generated += audio.shape[-1] / model.sr
        scenes_path.write_text(json.dumps(scene_times, indent=2) + "\n", encoding="utf-8")
    elapsed = time.perf_counter() - started

    missing = [s.number for s in script.scenes if f"scene-{s.number:02d}" not in scene_times]
    if missing:
        raise SystemExit(f"scenes {missing} have no audio yet: run without --scenes first")
    timeline = assemble(out, script, model.sr)
    total = timeline[-1]["end"]
    (out / "timings.json").write_text(
        json.dumps({"book": book, "script": str(args.script), "seconds": total, "scenes": timeline}, indent=2) + "\n",
        encoding="utf-8",
    )
    sentences = [(s["start"], s["end"], s["text"]) for scene in timeline for s in scene["sentences"]]
    (out / "captions.vtt").write_text(scriptmd.webvtt(sentences), encoding="utf-8")

    metrics: dict[str, Any] = {
        "book": book,
        "model": "ResembleAI/chatterbox (multilingual)",
        "model_revision": weights.name,
        "device": torch.cuda.get_device_name(0) if device != "cpu" else platform.processor(),
        "seed": args.seed,
        "scenes_generated": sorted(wanted),
        "generated_seconds": round(generated, 2),
        "narration_seconds": round(total, 2),
        "target_seconds": script.meta.get("target_seconds"),
        "elapsed_seconds_including_model_load": round(elapsed, 2),
        "seconds_per_audio_minute": round(elapsed / (generated / 60), 2) if generated else None,
        "peak_vram_gib": round(torch.cuda.max_memory_allocated() / 2**30, 2) if device != "cpu" else None,
    }
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
