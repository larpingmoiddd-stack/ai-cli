# ai-cli uninstaller (Windows)
#
# Removes the program files and the PATH entry. Your saved API keys
# (~\.ai-cli\config.json) are KEPT unless you confirm deletion at the prompt.
#
# Run from PowerShell (no git needed):
#   irm https://raw.githubusercontent.com/larpingmoiddd-stack/ai-cli/main/uninstall.ps1 | iex
# or from a local copy of the repo:
#   powershell -ExecutionPolicy Bypass -File .\uninstall.ps1

$ErrorActionPreference = "Stop"

Write-Host ""
Write-Host "ai-cli uninstaller" -ForegroundColor Cyan
Write-Host "------------------" -ForegroundColor Cyan

# --- find installs --------------------------------------------------------------
$targets = @()
$localapp = Join-Path $env:LOCALAPPDATA "ai-cli"
if (Test-Path $localapp) { $targets += $localapp }
if ($PSScriptRoot -and (Test-Path (Join-Path $PSScriptRoot "ai.py"))) { $targets += $PSScriptRoot }

if ($targets.Count -eq 0) {
    Write-Host "[i] no ai-cli files found (checked $localapp and this folder)." -ForegroundColor Yellow
    Write-Host "    still cleaning the PATH entry below." -ForegroundColor Yellow
}

# --- remove from user PATH (exact match, case-insensitive) -----------------------
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($userPath) {
    $parts = $userPath.Split(";") | Where-Object {
        $_ -and
        ($_.TrimEnd("\") -ine $localapp) -and
        ((-not $PSScriptRoot) -or ($_.TrimEnd("\") -ine $PSScriptRoot))
    }
    $newPath = $parts -join ";"
    if ($newPath -ne $userPath) {
        [Environment]::SetEnvironmentVariable("Path", $newPath, "User")
        Write-Host "[ok] removed ai-cli from user PATH" -ForegroundColor Green
    } else {
        Write-Host "[i] PATH had no ai-cli entry" -ForegroundColor DarkGray
    }
}

# --- delete files ----------------------------------------------------------------
if ($targets.Count -gt 0) {
    Set-Location $env:USERPROFILE
    foreach ($t in $targets) {
        Write-Host "[ok] deleting $t" -ForegroundColor Green
        Remove-Item -Recurse -Force $t
    }
}

# --- saved keys -------------------------------------------------------------------
$cfg = Join-Path $env:USERPROFILE ".ai-cli"
if (Test-Path $cfg) {
    $answer = Read-Host "Delete saved API keys too? (y/N)"
    if ($answer -match "^[Yy]") {
        Remove-Item -Recurse -Force $cfg
        Write-Host "[ok] deleted $cfg - keys wiped" -ForegroundColor Green
    } else {
        Write-Host "[i] kept $cfg - your API keys survive the reinstall" -ForegroundColor DarkGray
    }
}

# --- done -------------------------------------------------------------------------
Write-Host ""
Write-Host "ai-cli removed. Open a NEW terminal for PATH changes to apply." -ForegroundColor Cyan
Write-Host ""
Write-Host "Reinstall the latest version with:" -ForegroundColor White
Write-Host "  irm https://raw.githubusercontent.com/larpingmoiddd-stack/ai-cli/main/install.ps1 | iex" -ForegroundColor Cyan
Write-Host ""
