# Narration

Narrates an approved video script with the Owner's cloned voice: Chatterbox Multilingual
(`MF-DEC-010`) on the Owner's GPU (`MF-DEC-004`), reference recording read in place from the private
recordings repository. Nothing it generates is committed (`MF-DEC-005`).

| File | Role |
| --- | --- |
| `scriptmd.py` | Reads `video/<kind>/script.md` (front matter, scenes, spoken text) and writes WebVTT (standard library) |
| `narrate.py` | Generates each sentence, trims silence, joins scenes; writes audio, timings, captions, metrics |
| `check.py` | Transcribes each scene with faster-whisper (`small.en`) and lists scenes above 5 % word error rate |
| `run.ps1` | Does it all on Windows for one or more books |

The environments use the blind test's exact pins (`../voice-blindtest/requirements-*.txt`).

## Run (Windows, NVIDIA GPU)

With the book repositories cloned next to each other under `C:\GitHub` and their scripts marked
`status: approved`, from this folder:

```powershell
powershell -ExecutionPolicy Bypass -File run.ps1                                       # the three trailers
powershell -ExecutionPolicy Bypass -File run.ps1 -Books software -Scenes 3 -Seed 2     # retake one scene
```

Output, per book, in `out\<book>\`: `narration.wav` (24 kHz mono, PerTh watermarked),
`scene-NN.wav`, `timings.json` (start and end of every scene and sentence), `captions.vtt`,
`metrics.json` and `qa.json` (word error rate per scene).

Each sentence is generated on its own, because long passages make the model repeat itself or
stop early; sentences are joined with 0.3 s of silence and scenes with 0.8 s. A retake regenerates
only the scenes named and rebuilds the joined files from the scene files already there. The seed
makes a take repeatable on the same machine and versions.
