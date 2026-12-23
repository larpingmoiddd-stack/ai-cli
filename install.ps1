# ai-cli installer (Windows)
#
# Option 1 - no git, one command (downloads everything to %LOCALAPPDATA%\ai-cli):
#   irm https://raw.githubusercontent.com/larpingmoiddd-stack/ai-cli/main/install.ps1 | iex
#
# Option 2 - from a clone / downloaded ZIP of this repo:
#   powershell -ExecutionPolicy Bypass -File .\install.ps1

$ErrorActionPreference = "Stop"
try {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
} catch {}

Write-Host ""
Write-Host "ai-cli installer" -ForegroundColor Cyan
Write-Host "----------------" -ForegroundColor Cyan

# --- pick install dir: local repo copy if present, else %LOCALAPPDATA%\ai-cli ---
$local = ($PSScriptRoot -and (Test-Path (Join-Path $PSScriptRoot "ai.py")))
if ($local) {
    $dir = $PSScriptRoot
    Write-Host "install mode: using this folder ($dir)"
} else {
    $dir = Join-Path $env:LOCALAPPDATA "ai-cli"
    Write-Host "install mode: no git needed, downloading to $dir"
}

New-Item -ItemType Directory -Force -Path $dir | Out-Null

# --- bootstrap: download the files if there's no local copy ---
if (-not $local) {
    $base = "https://raw.githubusercontent.com/larpingmoiddd-stack/ai-cli/main/"
    foreach ($f in @("ai.py", "ai.bat", "README.md", "LICENSE")) {
        Write-Host "  downloading $f" -ForegroundColor DarkGray
        Invoke-WebRequest -Uri ($base + $f) -OutFile (Join-Path $dir $f) -UseBasicParsing
    }
    Write-Host "[ok] files downloaded" -ForegroundColor Green
}

# --- Python check -------------------------------------------------------------
$py = Get-Command py -ErrorAction SilentlyContinue
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $py -and -not $python) {
    Write-Host ""
    Write-Host "[!] Python not found. Install it first (free, ~30 MB):" -ForegroundColor Yellow
    Write-Host "    winget install -e --id Python.Python.3.12" -ForegroundColor Yellow
    Write-Host "    ...or from https://www.python.org/downloads/" -ForegroundColor Yellow
    Write-Host "    (tick 'Add python.exe to PATH' in the installer)" -ForegroundColor Yellow
    Write-Host "    then re-run this installer" -ForegroundColor Yellow
    return
}
Write-Host "[ok] Python found" -ForegroundColor Green

# --- PATH (safe method: no truncation, no duplicates) -------------------------
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($null -eq $userPath) { $userPath = "" }
if ($userPath -notlike "*$dir*") {
    $newPath = $userPath.TrimEnd(";")
    if ($newPath) { $newPath = $newPath + ";" }
    [Environment]::SetEnvironmentVariable("Path", ($newPath + $dir), "User")
    Write-Host "[ok] added to user PATH (open a NEW terminal to pick it up)" -ForegroundColor Green
} else {
    Write-Host "[ok] already on PATH" -ForegroundColor Green
}

# --- next steps ---------------------------------------------------------------
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "  1. Free API key (no card):" -ForegroundColor White
Write-Host "     https://aistudio.google.com/api-keys" -ForegroundColor Cyan
Write-Host "  2. Save it (NEW terminal):" -ForegroundColor White
Write-Host "     ai config --key YOUR_KEY" -ForegroundColor Cyan
Write-Host "  3. Try it:" -ForegroundColor White
Write-Host "     ai hello" -ForegroundColor Cyan
Write-Host ""
