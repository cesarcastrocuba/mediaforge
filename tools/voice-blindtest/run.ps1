# Blind test of the cloned voice (MF-DEC-003) on the Owner's Windows PC with an NVIDIA GPU (MF-DEC-004).
# Needs uv (https://docs.astral.sh/uv/) and an NVIDIA driver. First run downloads Python 3.12,
# PyTorch with CUDA and the models (several GB). Usage, from this folder:
#   powershell -ExecutionPolicy Bypass -File run.ps1 -Voice C:\GitHub\mediaforge-voice
param(
    [string]$Voice = "C:\GitHub\mediaforge-voice",
    [string]$Reference = "en-02"
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:HF_HUB_DISABLE_TELEMETRY = "1"
$env:PYTHONUTF8 = "1"

function Invoke-Step([string]$Label, [scriptblock]$Command) {
    Write-Host "== $Label"
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$Label failed (exit $LASTEXITCODE)" }
}

$ref = Join-Path $Voice "recordings\en\$Reference.wav"
$refText = Join-Path $Voice "recordings\en\$Reference.txt"
if (-not (Test-Path $refText)) { $refText = Join-Path $Voice "prompts\en\$Reference.txt" }
if (-not (Test-Path $ref)) { throw "Reference recording not found: $ref" }

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw "uv not found: install it (winget install --id=astral-sh.uv -e), then open a new PowerShell."
}
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"

Invoke-Step "GPU" { nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv }

foreach ($env_name in "chatterbox", "qwen", "whisper") {
    $venv = ".venv-$env_name"
    if (-not (Test-Path $venv)) {
        Invoke-Step "Create $venv" { uv venv $venv --python 3.12 }
    }
    # Re-run on every start, so a changed pin reaches an existing environment (a no-op otherwise).
    Invoke-Step "Install $env_name" { uv pip install --python $venv -r "requirements-$env_name.txt" --torch-backend auto }
}

Invoke-Step "Chatterbox Multilingual" { & .\.venv-chatterbox\Scripts\python.exe engine.py --engine chatterbox --ref $ref --ref-text $refText }
Invoke-Step "Qwen3-TTS" { & .\.venv-qwen\Scripts\python.exe engine.py --engine qwen --ref $ref --ref-text $refText }
Invoke-Step "faster-whisper" { & .\.venv-whisper\Scripts\python.exe whisper.py --device cpu }
Invoke-Step "Label A/B" { & .\.venv-whisper\Scripts\python.exe blindtest.py label }

Write-Host ""
Write-Host "Listen to out\blind\*.wav, fill in out\scores.csv (1 to 5), then run:"
Write-Host "  .\.venv-whisper\Scripts\python.exe blindtest.py reveal"
