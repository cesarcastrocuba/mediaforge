"""Generate the blind-test passages with one cloned-voice engine (MF-DEC-003).

Runs inside that engine's own virtual environment, on the Owner's GPU (MF-DEC-004)::

    python engine.py --engine chatterbox --ref <recordings>/en-02.wav --ref-text <prompts>/en-02.txt \
        --texts texts.json --out out

Writes ``out/<engine>/<passage>.wav`` and ``out/<engine>/metrics.json`` (audio seconds, GPU
seconds per minute of audio, peak VRAM). The reference recording is read in place and never
copied.
"""

from __future__ import annotations

import argparse
import json
import platform
import time
from pathlib import Path
from typing import Any

ENGINES = ("chatterbox", "qwen")
QWEN_MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"


def _write(path: Path, audio: Any, rate: int) -> float:
    import numpy as np
    import soundfile as sf

    samples = np.asarray(audio, dtype="float32").squeeze()
    sf.write(str(path), samples, rate, subtype="PCM_16")
    return float(samples.shape[-1]) / rate


def _chatterbox(passages: list[dict[str, str]], ref: Path, out: Path, device: str) -> dict[str, float]:
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS

    model = ChatterboxMultilingualTTS.from_pretrained(device=device)
    model.prepare_conditionals(str(ref))
    seconds = 0.0
    for passage in passages:
        wav = model.generate(passage["text"], language_id="en")
        seconds += _write(out / f"{passage['id']}.wav", wav.cpu().numpy(), model.sr)
    return {"audio_seconds": seconds}


def _qwen(passages: list[dict[str, str]], ref: Path, ref_text: str, out: Path, device: str) -> dict[str, float]:
    import torch
    from qwen_tts import Qwen3TTSModel

    model = Qwen3TTSModel.from_pretrained(
        QWEN_MODEL, device_map=device, dtype=torch.bfloat16, attn_implementation="sdpa"
    )
    prompt = model.create_voice_clone_prompt(ref_audio=str(ref), ref_text=ref_text)
    seconds = 0.0
    for passage in passages:
        wavs, rate = model.generate_voice_clone(text=passage["text"], language="English", voice_clone_prompt=prompt)
        seconds += _write(out / f"{passage['id']}.wav", wavs[0], rate)
    return {"audio_seconds": seconds}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--engine", choices=ENGINES, required=True)
    parser.add_argument("--ref", type=Path, required=True, help="reference recording (WAV)")
    parser.add_argument("--ref-text", type=Path, required=True, help="its transcript")
    parser.add_argument("--texts", type=Path, default=Path(__file__).with_name("texts.json"))
    parser.add_argument("--out", type=Path, default=Path("out"))
    args = parser.parse_args()

    import torch

    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    if device == "cpu":
        print("WARNING: no CUDA GPU found; this will be very slow and its timings mean nothing.")
    passages = json.loads(args.texts.read_text(encoding="utf-8"))["passages"]
    out = args.out / args.engine
    out.mkdir(parents=True, exist_ok=True)
    ref_text = " ".join(args.ref_text.read_text(encoding="utf-8").split())

    if device != "cpu":
        torch.cuda.reset_peak_memory_stats()
    started = time.perf_counter()
    if args.engine == "chatterbox":
        result = _chatterbox(passages, args.ref, out, device)
    else:
        result = _qwen(passages, args.ref, ref_text, out, device)
    elapsed = time.perf_counter() - started

    metrics: dict[str, Any] = {
        "engine": args.engine,
        "model": QWEN_MODEL if args.engine == "qwen" else "ResembleAI/chatterbox (multilingual)",
        "device": torch.cuda.get_device_name(0) if device != "cpu" else platform.processor(),
        "torch": torch.__version__,
        "passages": len(passages),
        "audio_seconds": round(result["audio_seconds"], 2),
        "elapsed_seconds_including_model_load": round(elapsed, 2),
        "seconds_per_audio_minute": round(elapsed / (result["audio_seconds"] / 60), 2),
        "peak_vram_gib": round(torch.cuda.max_memory_allocated() / 2**30, 2) if device != "cpu" else None,
    }
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
