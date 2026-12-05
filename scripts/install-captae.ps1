# Installs the plugin for Captae's bundled download engine and verifies it through Captae.
#
#   powershell -ExecutionPolicy Bypass -File .\scripts\install-captae.ps1
#   irm https://raw.githubusercontent.com/Yabuki0707/yt-dlp-mrds66/main/scripts/install-captae.ps1 | iex
#   powershell -ExecutionPolicy Bypass -File .\scripts\install-captae.ps1 -Uninstall
#
# The one-line form works from any directory: when there is no checkout next to
# the script, the plugin files are fetched from the repository.

[CmdletBinding()]
param(
    [switch]$Uninstall,
    [switch]$SkipVerify,
    [string]$CaptaePath,
    [string]$ProbeUrl = 'https://www.mrds66.com/archives/200543/'
)

$ErrorActionPreference = 'Stop'

$RemoteBase = 'https://raw.githubusercontent.com/Yabuki0707/yt-dlp-mrds66/main/yt_dlp_plugins'
$PluginFiles = @(
    '__init__.py',
    'extractor/__init__.py',
    'extractor/mrds66.py',
    'extractor/_mrds_parser.py'
)
$PluginsRoot = Join-Path $env:APPDATA 'yt-dlp\plugins'
$PackageDir = Join-Path $PluginsRoot 'yt-dlp-mrds66'
$Target = Join-Path $PackageDir 'yt_dlp_plugins'

function Write-Step([string]$Message) {
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Find-Captae {
    $candidates = @()
    if ($CaptaePath) { $candidates += $CaptaePath }
    $candidates += (Join-Path $env:LOCALAPPDATA 'Captae\captae.exe')
    $command = Get-Command 'captae' -ErrorAction SilentlyContinue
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

$Source = if ($PSScriptRoot) { Join-Path (Split-Path -Parent $PSScriptRoot) 'yt_dlp_plugins' } else { '' }
$IsRemote = -not $Source -or -not (Test-Path (Join-Path $Source 'extractor\mrds66.py'))
if ($IsRemote) {
    Write-Step 'Fetching plugin files'
    $Source = Join-Path ([System.IO.Path]::GetTempPath()) ('yt-dlp-mrds66-' + [guid]::NewGuid().ToString('N'))
    foreach ($file in $PluginFiles) {
        $destination = Join-Path $Source ($file -replace '/', '\')
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destination) | Out-Null
        Invoke-WebRequest -Uri "$RemoteBase/$file" -OutFile $destination -UseBasicParsing
    }
}

Write-Step "Installing plugin for Captae"
New-Item -ItemType Directory -Force -Path $PackageDir | Out-Null
if (Test-Path $Target) {
    Remove-Item -Recurse -Force $Target
}
Copy-Item -Path $Source -Destination $Target -Recurse -Force
Get-ChildItem -Path $Target -Recurse -Directory -Filter '__pycache__' -ErrorAction SilentlyContinue |
    Remove-Item -Recurse -Force
if ($IsRemote) {
    Remove-Item -Recurse -Force $Source -ErrorAction SilentlyContinue
}

$captae = Find-Captae
if (-not $captae) {
    Write-Host "Installed, but Captae was not found in the default location." -ForegroundColor Yellow
    Write-Host "Open Captae once, then verify with:" -ForegroundColor Yellow
    Write-Host "  captae probe `"$ProbeUrl`" --json" -ForegroundColor Gray
    exit 0
}

if ($SkipVerify) {
    Write-Host "Installed. Verification skipped." -ForegroundColor Green
    exit 0
}

Write-Step "Verifying through Captae: $captae"
$previousPreference = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
$output = & $captae probe $ProbeUrl --json 2>&1
$ErrorActionPreference = $previousPreference
$text = $output -join "`n"

if ($text -match '"site"\s*:\s*"Mrds66"') {
    Write-Host "Captae recognizes the site: Mrds66" -ForegroundColor Green
    Write-Host "Restart Captae if it was already open, then paste a link." -ForegroundColor Gray
    exit 0
}

Write-Host "Plugin installed, but Captae did not confirm site recognition." -ForegroundColor Yellow
Write-Host "Last lines of output:" -ForegroundColor Gray
$output | Select-Object -Last 6
exit 1
