# Narration

Narrates an approved video script with the Owner's cloned voice: Chatterbox Multilingual
(`MF-DEC-010`) on the Owner's GPU (`MF-DEC-004`), reference recording read in place from the private
recordings repository. Nothing it generates is committed (`MF-DEC-005`).

| File | Role |
| --- | --- |
| `narrate.py` | Generates takes of whole sentences, trims, levels and fades them, joins scenes; writes audio, timings, captions, metrics |
| `check.py` | Transcribes each scene with faster-whisper (`small.en`) with word times, lists scenes above `quality.max_wer`, and times the script's words and captions on what it heard |
| `podcast.py` | Exports `narration.mp3` for podcasts with FFmpeg: a gentle speech compressor, then two-pass `loudnorm` to -16 LUFS and -1.5 dBTP, mono 96 kbit/s, ID3 title (standard library) |

The script reader is `mediaforge.script` from this checkout (standard library). The environments
use the blind test's exact pins (`../voice-blindtest/requirements-*.txt`).

## Run

`mediaforge narrate` runs these scripts on Windows, Linux or macOS, with the settings of
`mediaforge.toml` (MF-DEC-013): `voice.reference` (your WAV, read in place) and `voice.consent`
are required, `sources.repositories` says where the source repositories are and `output.folder` where the
files go. It creates the two environments with uv in the user's cache folder (or `output.cache`),
narrates each book, checks it with `check.py`, narrates again with the next seed only the scenes
above `quality.max_wer` (up to `quality.attempts` takes in all) and exports the MP3 when FFmpeg is
installed. An NVIDIA GPU makes it fast (MF-DEC-004); without one it runs, slowly, on the CPU. A book whose script,
reference recording, voice settings and tools did not change is not narrated again
(`narration.key`); `--force` does. The weights are loaded at `voice.model_revision`, and
`metrics.json` records the commit used (`model_revision`), which is the value to pin.

```sh
mediaforge narrate solutions software enterprise           # names under sources.repositories, or paths
mediaforge narrate software --scenes 3 --seed 2            # narrate one scene again
mediaforge podcast software                                # the MP3 again, without narrating
```

Output, per video, in `<output.folder>/<book>/<video>/` (`<video>` is the script's folder under
`video/`, such as `overview`): `narration.wav` (24 kHz mono, PerTh watermarked), `narration.mp3`
(when FFmpeg is installed),
`scene-NN.wav`, `timings.json` (start and end of every scene, sentence and word), `captions.vtt`,
`metrics.json` and `qa.json` (word error rate per scene).

Sentences are generated in takes of up to 220 characters (one to a few sentences): long passages
make the model repeat itself or stop early, while one sentence per take loses the intonation that
links sentences. Each take keeps 0.08 s before and up to 0.12 s after its speech, so breath and the decay
of the last word are not cut, while a short, quiet, noise-like sound after the last word (or
before the first) is left out: the model often adds a breath or mouth click there, which was heard at the
joins; it is brought to a common speech level (at most 4 dB of gain) and
faded in and out. Takes are joined with 0.42 s of silence after a full stop and 0.50 s after a
question, varied by up to 0.06 s from the seed; scenes with 0.85 s. A take shorter than 0.035 s or longer than 0.16 s per character was cut or ran on, so it is
generated again with another seed (three attempts in all). `narrate.py` first shares a take's
time among its sentences in proportion to their length; `check.py` then replaces those estimates
with Whisper's word times (MF-DEC-007): the script's words keep their exact text and take the times
of the words Whisper heard (matched in order; a word heard differently, such as "180" heard as "one
hundred eighty", takes the time between its neighbours), sentences start on their first word, and
each caption cue starts on its first word and ends 0.4 s after its last, or when the next starts. A retake regenerates only the
scenes named and rebuilds the joined files from the scene files already there. The seed makes a
take repeatable on the same machine and versions.
