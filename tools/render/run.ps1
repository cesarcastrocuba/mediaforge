# Render the narrated book videos (MF-DEC-002, MF-DEC-007) on the Owner's Windows PC, after
# tools/narrate. Needs uv, Node.js 22.19 or newer and FFmpeg. Usage, from this folder:
#   powershell -ExecutionPolicy Bypass -File run.ps1                          # the three trailers
#   powershell -ExecutionPolicy Bypass -File run.ps1 -Books software
param(
    [string]$Books = "solutions,software,enterprise",
    [string]$Root = "C:\GitHub",
    [string]$Kind = "trailer",
    [string]$Narration = "..\narrate\out"
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:HYPERFRAMES_NO_TELEMETRY = "1"
$env:DO_NOT_TRACK = "1"
$env:PYTHONUTF8 = "1"

function Invoke-Step([string]$Label, [scriptblock]$Command) {
    Write-Host "== $Label"
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$Label failed (exit $LASTEXITCODE)" }
}

foreach ($tool in "uv", "node", "npm", "ffmpeg") {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { throw "$tool not found on PATH" }
}
# The exact HyperFrames version of package-lock.json.
Invoke-Step "Install HyperFrames" { npm ci --no-audit --no-fund }

# A render killed half way leaves HyperFrames' browser install locks behind, and every later render
# then waits on them forever without a message. Clear stale ones when no render is running.
$cache = Join-Path $env:USERPROFILE ".cache\hyperframes"
if ((Test-Path $cache) -and -not (Get-CimInstance Win32_Process -Filter "Name='node.exe'" |
        Where-Object { $_.CommandLine -match "hyperframes" })) {
    Get-ChildItem $cache -Force -Filter ".chrome*" |
        Where-Object { ($_.Name -like ".chrome.install*.lock" -or $_.Name -like ".chrome-staging-*") -and
            $_.LastWriteTime -lt (Get-Date).AddMinutes(-10) } |
        ForEach-Object { Write-Host "   removing stale $($_.Name)"; Remove-Item $_.FullName -Recurse -Force }
}

foreach ($book in ($Books -split ",")) {
    $repo = Join-Path $Root "handbook-$($book.Trim())-architecture"
    $name = (Select-String -Path (Join-Path $repo "video\$Kind\script.md") -Pattern '^book:\s*(.+)$' | Select-Object -First 1).Matches[0].Groups[1].Value.Trim()
    $voice = Join-Path $Narration $name
    $project = "out\$name\project"
    Invoke-Step "Compose $book" {
        uv run --project ..\.. mediaforge compose $repo --kind $Kind --narration $voice --out $project
    }
    Invoke-Step "Render $book" { npx hyperframes render $project -o "out\$name\render.mp4" --quiet }
    # One fixed loudness for every video (MF-DEC-007): -16 LUFS, -1.5 dBTP, like the podcast audio.
    Invoke-Step "Loudness $book" {
        ffmpeg -hide_banner -loglevel error -y -i "out\$name\render.mp4" -c:v copy `
            -af "loudnorm=I=-16:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 160k -movflags +faststart "out\$name\video.mp4"
    }
    Invoke-Step "Poster $book" {
        ffmpeg -hide_banner -loglevel error -y -ss 4 -i "out\$name\video.mp4" -frames:v 1 -q:v 2 "out\$name\poster.jpg"
    }
    Copy-Item "$project\captions.vtt" "out\$name\captions.vtt"
    Remove-Item "out\$name\render.mp4"  # intermediate before loudness; video.mp4 is the result
    Write-Host "   out\$name\video.mp4, poster.jpg, captions.vtt"
}
