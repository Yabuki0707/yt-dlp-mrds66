# Installs the plugin for a standalone yt-dlp and verifies it with yt-dlp.
#
#   powershell -ExecutionPolicy Bypass -File .\install-ytdlp.ps1
#   powershell -ExecutionPolicy Bypass -File .\install-ytdlp.ps1 -Uninstall
#   irm https://raw.githubusercontent.com/Yabuki0707/yt-dlp-mrds66/main/install-ytdlp.ps1 | iex
#
# The one-line form works from any directory: when there is no checkout next to
# the script, the plugin files are fetched from the repository.

[CmdletBinding()]
param(
    [switch]$Uninstall,
    [switch]$SkipVerify,
    [string]$YtDlpPath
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

function Find-YtDlp {
    $candidates = @()
    if ($YtDlpPath) { $candidates += $YtDlpPath }
    $command = Get-Command 'yt-dlp' -ErrorAction SilentlyContinue
    if ($command) { $candidates += $command.Source }
    $candidates += (Join-Path $env:LOCALAPPDATA 'Captae\yt-dlp\yt-dlp.exe')
    return $candidates | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
}

function Invoke-Installer {
    if ($Uninstall) {
        if (Test-Path $PackageDir) {
            Remove-Item -Recurse -Force $PackageDir
            Write-Host "Removed $PackageDir" -ForegroundColor Green
        }
        else {
            Write-Host "Nothing to remove: $PackageDir does not exist" -ForegroundColor Yellow
        }
        return 0
    }

    $source = if ($PSScriptRoot) { Join-Path $PSScriptRoot 'yt_dlp_plugins' } else { '' }
    $isRemote = -not $source -or -not (Test-Path (Join-Path $source 'extractor\mrds66.py'))
    if ($isRemote) {
        Write-Step 'Fetching plugin files'
        $source = Join-Path ([System.IO.Path]::GetTempPath()) ('yt-dlp-mrds66-' + [guid]::NewGuid().ToString('N'))
        foreach ($file in $PluginFiles) {
            $destination = Join-Path $source ($file -replace '/', '\')
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destination) | Out-Null
            Invoke-WebRequest -Uri "$RemoteBase/$file" -OutFile $destination -UseBasicParsing
        }
    }

    Write-Step "Installing to $Target"
    New-Item -ItemType Directory -Force -Path $PackageDir | Out-Null
    if (Test-Path $Target) {
        Remove-Item -Recurse -Force $Target
    }
    Copy-Item -Path $source -Destination $Target -Recurse -Force
    Get-ChildItem -Path $Target -Recurse -Directory -Filter '__pycache__' -ErrorAction SilentlyContinue |
        Remove-Item -Recurse -Force
    if ($isRemote) {
        Remove-Item -Recurse -Force $source -ErrorAction SilentlyContinue
    }

    if ($SkipVerify) {
        Write-Host 'Installed. Verification skipped.' -ForegroundColor Green
        return 0
    }

    $ytDlp = Find-YtDlp
    if (-not $ytDlp) {
        Write-Host 'Installed, but yt-dlp was not found.' -ForegroundColor Yellow
        Write-Host 'Verify later with:' -ForegroundColor Yellow
        Write-Host '  yt-dlp --verbose --simulate "https://www.mrds66.com/archives/200543/"' -ForegroundColor Gray
        return 0
    }

    Write-Step "Verifying with $ytDlp"
    $previousPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $output = & $ytDlp --verbose --simulate 'https://www.mrds66.com/archives/200543/' 2>&1
    $ErrorActionPreference = $previousPreference
    $text = $output -join "`n"

    if ($text -match 'Mrds66IE') {
        Write-Host 'Plugin loaded: Mrds66IE' -ForegroundColor Green
        return 0
    }

    Write-Host 'Plugin installed, but the extractor did not appear in yt-dlp output.' -ForegroundColor Yellow
    $output | Select-Object -Last 8
    return 1
}

$exitCode = Invoke-Installer
if ($MyInvocation.MyCommand.Path) {
    exit $exitCode
}
$global:LASTEXITCODE = $exitCode
