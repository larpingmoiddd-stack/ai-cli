# ai-cli installer (Windows)
# Adds this folder to your user PATH so `ai` works from any terminal.
# Run from PowerShell:  powershell -ExecutionPolicy Bypass -File .\install.ps1

$dir = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host ""
Write-Host "ai-cli installer" -ForegroundColor Cyan
Write-Host "----------------" -ForegroundColor Cyan

# --- 1. Python check ---------------------------------------------------------
$py = Get-Command py -ErrorAction SilentlyContinue
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $py -and -not $python) {
    Write-Host "[!] Python not found." -ForegroundColor Yellow
    Write-Host "    Install it first (free, ~30 MB):  winget install -e --id Python.Python.3.12" -ForegroundColor Yellow
    Write-Host "    ...or from https://www.python.org/downloads/" -ForegroundColor Yellow
    Write-Host "    (check 'Add python.exe to PATH' in the installer)" -ForegroundColor Yellow
    Write-Host ""
    exit 1
}
Write-Host "[ok] Python found: $($py.Source)$($python.Source)" -ForegroundColor Green

# --- 2. PATH -----------------------------------------------------------------
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($null -eq $userPath) { $userPath = "" }
if ($userPath -notlike "*$dir*") {
    [Environment]::SetEnvironmentVariable("Path", "$userPath;$dir", "User")
    Write-Host "[ok] Added $dir to your user PATH" -ForegroundColor Green
    Write-Host "     (open a NEW terminal to pick it up)" -ForegroundColor DarkGray
} else {
    Write-Host "[ok] Already on PATH: $dir" -ForegroundColor Green
}

# --- 3. Next steps -----------------------------------------------------------
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "  1. Free API key (no card):" -ForegroundColor White
Write-Host "     https://aistudio.google.com/api-keys" -ForegroundColor Cyan
Write-Host "  2. Save it:" -ForegroundColor White
Write-Host "     ai config --key YOUR_KEY" -ForegroundColor Cyan
Write-Host "  3. Open a NEW terminal and try:" -ForegroundColor White
Write-Host "     ai hello" -ForegroundColor Cyan
Write-Host ""
