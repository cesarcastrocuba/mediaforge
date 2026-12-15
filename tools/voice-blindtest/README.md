# Cloned-voice blind test

The blind test of `MF-DEC-003`: Chatterbox Multilingual (MIT, PerTh watermark) against Qwen3-TTS
(Apache 2.0), cloned from the Owner's reference recording, on the Owner's GPU (`MF-DEC-004`). The
recordings stay in the private recordings repository and are read in place; nothing this tool
generates is committed (`MF-DEC-005`).

| File | Role |
| --- | --- |
| `texts.json` | The three passages every engine speaks: one trailer scene per book |
| `engine.py` | Generates the passages with one engine and records GPU time and peak VRAM |
| `whisper.py` | Transcribes them with faster-whisper (`small.en`) for the word error rate |
| `blindtest.py` | Labels the samples A/B at random, then reveals the scores (standard library) |
| `run.ps1` | Does it all on Windows: one virtual environment per engine (their pins conflict) |
| `requirements-*.txt` | Exact pins per environment |

## Run (Windows, NVIDIA GPU)

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and update the NVIDIA
   driver.
2. From this folder:
   `powershell -ExecutionPolicy Bypass -File run.ps1 -Voice C:\GitHub\mediaforge-voice`.
   The first run downloads Python 3.12, PyTorch with CUDA (`--torch-backend auto`) and the
   models from Hugging Face, several GB in total.
3. Listen to `out\blind\*.wav` and score each sample from 1 to 5 in `out\scores.csv` for
   likeness, naturalness and pronunciation. Do not open `out\.key.json`.
4. `.\.venv-whisper\Scripts\python.exe blindtest.py reveal` writes `out\result.md`: mean scores,
   word error rate, seconds of GPU time per minute of audio and peak VRAM per engine. Chatterbox
   wins a tie.

The reference is `en-02` by default (`-Reference en-07` picks another clip); its transcript is
`recordings\en\en-02.txt` if present, else the prompt.
