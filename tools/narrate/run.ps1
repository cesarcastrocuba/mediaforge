# Narrate the approved video scripts with the Owner's cloned voice (MF-DEC-010) on the Owner's
# Windows PC with an NVIDIA GPU (MF-DEC-004), then check each narration with faster-whisper.
# Needs uv and the book repositories cloned side by side. Usage, from this folder:
#   powershell -ExecutionPolicy Bypass -File run.ps1                      # the three trailers
#   powershell -ExecutionPolicy Bypass -File run.ps1 -Books software -Scenes 3 -Seed 2   # one retake
param(
    [string]$Books = "solutions,software,enterprise",
    [string]$Root = "C:\GitHub",
    [string]$Kind = "trailer",
    [string]$Voice = "C:\GitHub\mediaforge-voice",
    [string]$Reference = "en-02",
    [string]$Scenes = "",
    [int]$Seed = 1
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:HF_HUB_DISABLE_TELEMETRY = "1"
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"
$env:PYTHONUTF8 = "1"

function Invoke-Step([string]$Label, [scriptblock]$Command) {
    Write-Host "== $Label"
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$Label failed (exit $LASTEXITCODE)" }
}

$ref = Join-Path $Voice "recordings\en\$Reference.wav"
if (-not (Test-Path $ref)) { throw "Reference recording not found: $ref" }
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw "uv not found: install it (winget install --id=astral-sh.uv -e), then open a new PowerShell."
}

# The same exact pins as the blind test, in this tool's own environments.
foreach ($env_name in "chatterbox", "whisper") {
    $venv = ".venv-$env_name"
    if (-not (Test-Path $venv)) {
        Invoke-Step "Create $venv" { uv venv $venv --python 3.12 }
    }
    Invoke-Step "Install $env_name" { uv pip install --python $venv -r "..\voice-blindtest\requirements-$env_name.txt" --torch-backend auto }
}

$failed = @()
foreach ($book in ($Books -split ",")) {
    $script = Join-Path $Root "handbook-$book-architecture\video\$Kind\script.md"
    if (-not (Test-Path $script)) { throw "Script not found: $script (pull the book repository first)" }
    # Windows PowerShell drops an empty argument, so --scenes is only passed when given.
    $narrateArgs = @("narrate.py", "--script", $script, "--ref", $ref, "--out", "out", "--seed", $Seed)
    if ($Scenes) { $narrateArgs += @("--scenes", $Scenes) }
    Invoke-Step "Narrate $book" { & .\.venv-chatterbox\Scripts\python.exe @narrateArgs }
    $name = (Select-String -Path $script -Pattern '^book:\s*(.+)$' | Select-Object -First 1).Matches[0].Groups[1].Value.Trim()
    Write-Host "== Check $book"
    & .\.venv-whisper\Scripts\python.exe check.py --out "out\$name"
    if ($LASTEXITCODE -ne 0) { $failed += $book }
    # The podcast MP3 (FFmpeg, standard library); skipped with a warning when FFmpeg is missing.
    if (Get-Command ffmpeg -ErrorAction SilentlyContinue) {
        $title = (Select-String -Path $script -Pattern '^#\s+(.+)$' | Select-Object -First 1).Matches[0].Groups[1].Value.Trim()
        Invoke-Step "MP3 $book" { & .\.venv-whisper\Scripts\python.exe podcast.py --out "out\$name" --title $title }
    } else {
        Write-Host "WARNING: ffmpeg not found, no MP3 (winget install --id=Gyan.FFmpeg -e)."
    }
}

Write-Host ""
Write-Host "Listen to out\<book>\narration.wav (podcast: narration.mp3). Captions: out\<book>\captions.vtt."
if ($failed) { Write-Host "Scenes to retake (see out\<book>\qa.json): $($failed -join ', ')" }
