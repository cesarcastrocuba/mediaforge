"""Narrate a video script with the Owner's cloned voice (Chatterbox Multilingual, MF-DEC-010).

Runs inside the Chatterbox virtual environment, on the Owner's GPU (MF-DEC-004)::

    python narrate.py --script <book>/video/trailer/script.md --ref <recordings>/en-02.wav --out out

Each sentence is generated on its own (long passages make the model repeat or cut), trimmed of
silence and joined with short pauses. Writes, under ``out/<book>/``:

- ``scene-NN.wav`` per scene and ``narration.wav`` (all scenes, 24 kHz mono, PerTh watermarked);
- ``timings.json``: start and end of every scene and sentence in ``narration.wav``;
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
import time
from pathlib import Path
from typing import Any

import scriptmd

SENTENCE_PAUSE = 0.30  # seconds of silence between sentences of a scene
SCENE_PAUSE = 0.80  # and between scenes
EDGE = 0.05  # seconds kept before and after speech when trimming
THRESHOLD = 0.01  # amplitude counted as speech when trimming


def trim(samples: Any, rate: int) -> Any:
    import numpy as np

    loud = np.flatnonzero(np.abs(samples) > THRESHOLD)
    if loud.size == 0:
        return samples[:0]
    margin = int(EDGE * rate)
    return samples[max(loud[0] - margin, 0) : loud[-1] + margin + 1]


def _silence(seconds: float, rate: int) -> Any:
    import numpy as np

    return np.zeros(int(round(seconds * rate)), dtype="float32")


def _write(path: Path, samples: Any, rate: int) -> None:
    import soundfile as sf

    sf.write(str(path), samples, rate, subtype="PCM_16")


def narrate_scene(model: Any, scene: scriptmd.Scene, seed: int) -> tuple[Any, list[dict[str, Any]]]:
    import numpy as np
    import torch

    parts: list[Any] = []
    sentences: list[dict[str, Any]] = []
    at = 0.0
    for index, sentence in enumerate(scene.sentences()):
        torch.manual_seed(seed * 1000 + scene.number * 100 + index)
        wav = model.generate(sentence, language_id="en")
        audio = trim(np.asarray(wav.cpu().numpy(), dtype="float32").squeeze(), model.sr)
        if index:
            parts.append(_silence(SENTENCE_PAUSE, model.sr))
            at += SENTENCE_PAUSE
        length = audio.shape[-1] / model.sr
        sentences.append({"text": sentence, "start": round(at, 3), "end": round(at + length, 3)})
        parts.append(audio)
        at += length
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
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--scenes", default="", help="comma-separated scene numbers to regenerate (default: all)")
    parser.add_argument("--seed", type=int, default=1, help="change it for another take of the same text")
    parser.add_argument("--allow-draft", action="store_true", help="narrate a script that is not approved yet")
    args = parser.parse_args()

    script = scriptmd.parse(args.script.read_text(encoding="utf-8"))
    if script.meta.get("status") != "approved" and not args.allow_draft:
        raise SystemExit(f"{args.script} is not approved (status: {script.meta.get('status')})")
    book = script.meta.get("book") or args.script.parents[2].name
    out = args.out / book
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
    model = ChatterboxMultilingualTTS.from_pretrained(device=device)
    model.prepare_conditionals(str(args.ref))

    scenes_path = out / "scenes.json"
    scene_times: dict[str, Any] = json.loads(scenes_path.read_text(encoding="utf-8")) if scenes_path.exists() else {}
    generated = 0.0
    for scene in script.scenes:
        if scene.number not in wanted:
            continue
        name = f"scene-{scene.number:02d}"
        print(f"{book} {name}: {scene.title}")
        audio, sentences = narrate_scene(model, scene, args.seed)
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
