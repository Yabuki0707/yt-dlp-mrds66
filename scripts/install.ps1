# Installs or removes the yt-dlp-mrds66 plugin.
#
#   powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1
#   powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -Uninstall
#   powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -YtDlpPath "C:\path\to\yt-dlp.exe"

[CmdletBinding()]
param(
    [switch]$Uninstall,
    [switch]$SkipVerify,
    [string]$YtDlpPath
)

$ErrorActionPreference = 'Stop'

$Root = Split-Path -Parent $PSScriptRoot
$Source = Join-Path $Root 'yt_dlp_plugins'
$PluginsRoot = Join-Path $env:APPDATA 'yt-dlp\plugins'
$PackageDir = Join-Path $PluginsRoot 'yt-dlp-mrds66'
$Target = Join-Path $PackageDir 'yt_dlp_plugins'

function Write-Step([string]$Message) {
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Find-YtDlp {
    $candidates = @()
    if ($YtDlpPath) { $candidates += $YtDlpPath }
    $candidates += (Join-Path $env:LOCALAPPDATA 'Captae\yt-dlp\yt-dlp.exe')
    $command = Get-Command 'yt-dlp' -ErrorAction SilentlyContinue
    if ($command) { $candidates += $command.Source }
    return $candidates | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
}

if ($Uninstall) {
    if (Test-Path $PackageDir) {
        Remove-Item -Recurse -Force $PackageDir
        Write-Host "Removed $PackageDir" -ForegroundColor Green
    }
    else {
        Write-Host "Nothing to remove: $PackageDir does not exist" -ForegroundColor Yellow
    }
    exit 0
}

if (-not (Test-Path $Source)) {
    throw "Cannot find $Source. Run this script from the repository checkout."
}

Write-Step "Installing to $Target"
New-Item -ItemType Directory -Force -Path $PackageDir | Out-Null
if (Test-Path $Target) {
    Remove-Item -Recurse -Force $Target
}
Copy-Item -Path $Source -Destination $Target -Recurse -Force
Get-ChildItem -Path $Target -Recurse -Directory -Filter '__pycache__' -ErrorAction SilentlyContinue |
    Remove-Item -Recurse -Force

if ($SkipVerify) {
    Write-Host "Installed. Verification skipped." -ForegroundColor Green
    exit 0
}

$ytDlp = Find-YtDlp
if (-not $ytDlp) {
    Write-Host "Installed, but yt-dlp was not found." -ForegroundColor Yellow
    Write-Host "Open Captae or install yt-dlp, then verify with:" -ForegroundColor Yellow
    Write-Host '  yt-dlp --verbose --simulate "https://www.mrds66.com/archives/200543/"' -ForegroundColor Gray
    exit 0
}

Write-Step "Verifying with $ytDlp"
$previousPreference = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
$output = & $ytDlp --verbose --simulate 'https://www.mrds66.com/archives/200543/' 2>&1
$ErrorActionPreference = $previousPreference
$text = $output -join "`n"

if ($text -match 'Mrds66IE') {
    Write-Host "Plugin loaded: Mrds66IE" -ForegroundColor Green
    exit 0
}

Write-Host "Plugin directory installed, but the extractor did not appear in yt-dlp output." -ForegroundColor Yellow
Write-Host "Last lines of output:" -ForegroundColor Gray
$output | Select-Object -Last 8
exit 1
