"""Export a narration as a podcast MP3 with FFmpeg. Standard library only (FFmpeg must be on PATH).

Runs after ``narrate.py``::

    python podcast.py --out out/<book>/overview --title "Solutions Architecture Handbook: overview"

A gentle speech compressor (3:1 above -28 dBFS) first, because the narration's peaks are high for
its average level and ``loudnorm`` alone stops about 1.5 LU short of the target under the peak
limit; then two-pass EBU R128 ``loudnorm`` to the usual podcast target (-16 LUFS integrated, -1.5
dBTP true peak, 11 LU range), and mono MP3 with ID3 tags. Writes ``narration.mp3`` next to
``narration.wav``; like every generated file it is never committed (MF-DEC-005).
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

LUFS, TRUE_PEAK, LRA = -16.0, -1.5, 11.0
BITRATE = "96k"  # mono speech; 96 kbit/s is transparent for a voice at 24 kHz
RATE = 44100  # MP3 players and podcast apps expect 44.1 kHz
COMPRESSOR = "acompressor=threshold=-28dB:ratio=3:attack=5:release=120:makeup=1"
COMMENT = "The voice was generated with artificial intelligence from the author's own."
MEASURED = ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")


def loudnorm(
    measured: dict[str, str] | None = None, lufs: float = LUFS, true_peak: float = TRUE_PEAK, lra: float = LRA
) -> str:
    """The filter chain: compressor and ``loudnorm``, the measuring pass without ``measured``, the linear second pass with it."""
    base = f"{COMPRESSOR},loudnorm=I={lufs}:TP={true_peak}:LRA={lra}"
    if measured is None:
        return base + ":print_format=json"
    keys = ("measured_I", "measured_TP", "measured_LRA", "measured_thresh", "offset")
    values = ":".join(f"{key}={measured[name]}" for key, name in zip(keys, MEASURED, strict=True))
    return f"{base}:{values}:linear=true:print_format=summary"


def parse_measurement(stderr: str) -> dict[str, str]:
    """The JSON block ``loudnorm`` prints at the end of the measuring pass."""
    blocks = re.findall(r"\{[^{}]*\}", stderr)
    for block in reversed(blocks):
        data = json.loads(block)
        if all(name in data for name in MEASURED):
            return {name: str(data[name]) for name in MEASURED}
    raise ValueError("FFmpeg printed no loudnorm measurement")


def encode_command(
    ffmpeg: str,
    wav: Path,
    mp3: Path,
    measured: dict[str, str],
    tags: dict[str, str],
    *,
    lufs: float = LUFS,
    true_peak: float = TRUE_PEAK,
    lra: float = LRA,
    bitrate: str = BITRATE,
) -> list[str]:
    command = [ffmpeg, "-hide_banner", "-y", "-i", str(wav), "-af", loudnorm(measured, lufs, true_peak, lra)]
    command += ["-ar", str(RATE), "-ac", "1", "-c:a", "libmp3lame", "-b:a", bitrate, "-id3v2_version", "3"]
    for key, value in tags.items():
        command += ["-metadata", f"{key}={value}"]
    return [*command, str(mp3)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True, help="the video's output folder (out/<book>/<video>)")
    parser.add_argument("--title", default="", help="episode title (default: the folder name)")
    parser.add_argument("--artist", default="", help="episode artist (default: none)")
    parser.add_argument("--comment", default=COMMENT, help="the AI-voice note in the ID3 comment")
    parser.add_argument("--lufs", type=float, default=LUFS, help="integrated loudness target")
    parser.add_argument("--true-peak", type=float, default=TRUE_PEAK, help="true peak ceiling, dBTP")
    parser.add_argument("--lra", type=float, default=LRA, help="loudness range target, LU")
    parser.add_argument("--kbps", type=int, default=int(BITRATE.rstrip("k")), help="MP3 bit rate")
    args = parser.parse_args()

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("ffmpeg not found: install it (winget install --id=Gyan.FFmpeg -e), then open a new shell.")
    wav, mp3 = args.out / "narration.wav", args.out / "narration.mp3"
    if not wav.exists():
        raise SystemExit(f"{wav} not found: run narrate.py first")

    levels = {"lufs": args.lufs, "true_peak": args.true_peak, "lra": args.lra}
    measure = [ffmpeg, "-hide_banner", "-i", str(wav), "-af", loudnorm(None, **levels), "-f", "null", "-"]
    measured = parse_measurement(subprocess.run(measure, capture_output=True, text=True, check=True).stderr)
    tags = {
        "title": args.title or args.out.name,
        "comment": args.comment,
    }
    if args.artist:
        tags["artist"] = args.artist
    encode = encode_command(ffmpeg, wav, mp3, measured, tags, bitrate=f"{args.kbps}k", **levels)
    subprocess.run(encode, capture_output=True, text=True, check=True)
    print(
        f"{mp3}: {mp3.stat().st_size / 1e6:.1f} MB; {measured['input_i']} LUFS after compression, normalized to {args.lufs} LUFS"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
