# Auto-detects Windows environment (Captae, standalone yt-dlp, mrds66 plugin),
# lets the user choose an installation plan interactively or via -Action, and verifies.
#
#   powershell -ExecutionPolicy Bypass -File .\install.ps1
#   powershell -ExecutionPolicy Bypass -File .\install.ps1 -CheckOnly
#   powershell -ExecutionPolicy Bypass -File .\install.ps1 -CheckJson
#   powershell -ExecutionPolicy Bypass -File .\install.ps1 -Action captae-and-plugin
#   powershell -ExecutionPolicy Bypass -File .\install.ps1 -Action ytdlp-plugin
#   powershell -ExecutionPolicy Bypass -File .\install.ps1 -Action uninstall

[CmdletBinding()]
param(
    [ValidateSet('', 'auto', 'captae-and-plugin', 'captae-plugin', 'ytdlp-plugin', 'all-shared', 'uninstall')]
    [string]$Action = '',
    [switch]$CheckOnly,
    [switch]$CheckJson,
    [switch]$OpenPage,
    [switch]$Uninstall,
    [switch]$SkipVerify,
    [string]$CaptaePath,
    [string]$YtDlpPath,
    [string]$ProbeUrl = 'https://www.mrds66.com/archives/200543/'
)

$ErrorActionPreference = 'Stop'

$RemoteBase = 'https://raw.githubusercontent.com/Yabuki0707/yt-dlp-mrds66/main/yt_dlp_plugins'
$CaptaeReleaseApi = 'https://api.github.com/repos/sol1560/Captae/releases/latest'
$CaptaeReleaseUrl = 'https://github.com/sol1560/Captae/releases/latest'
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
    if ($env:LOCALAPPDATA) {
        $candidates += (Join-Path $env:LOCALAPPDATA 'Captae\captae.exe')
        $candidates += (Join-Path $env:LOCALAPPDATA 'Programs\Captae\captae.exe')
    }
    if ($env:ProgramFiles) {
        $candidates += (Join-Path $env:ProgramFiles 'Captae\captae.exe')
    }
    $regPaths = @(
        'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
    )
    foreach ($regPath in $regPaths) {
        $items = Get-ItemProperty -Path $regPath -ErrorAction SilentlyContinue |
            Where-Object { $_.DisplayName -match 'Captae' }
        foreach ($item in $items) {
            if ($item.InstallLocation) {
                $loc = ([string]$item.InstallLocation).Trim().Trim('"')
                if ($loc) {
                    $exe = Join-Path $loc 'captae.exe'
                    if (Test-Path -LiteralPath $exe) { $candidates += $exe }
                }
            }
            if ($item.DisplayIcon) {
                $iconPath = (([string]$item.DisplayIcon) -split ',')[0].Trim().Trim('"')
                if ($iconPath -and (Test-Path -LiteralPath $iconPath) -and ($iconPath -match 'captae\.exe$')) {
                    $candidates += $iconPath
                }
            }
        }
    }
    $command = Get-Command 'captae' -ErrorAction SilentlyContinue
    if ($command) { $candidates += $command.Source }
    return $candidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
}

function Find-YtDlp {
    $candidates = @()
    if ($YtDlpPath) { $candidates += $YtDlpPath }
    $command = Get-Command 'yt-dlp' -ErrorAction SilentlyContinue
    if ($command) { $candidates += $command.Source }
    if ($env:LOCALAPPDATA) {
        $candidates += (Join-Path $env:LOCALAPPDATA 'Captae\yt-dlp\yt-dlp.exe')
    }
    return $candidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
}

function Get-EnvironmentState {
    $captae = Find-Captae
    $ytDlp = Find-YtDlp
    $pluginPath = Join-Path $Target 'extractor\mrds66.py'
    $pluginInstalled = Test-Path -LiteralPath $pluginPath
    return [pscustomobject]@{
        os              = 'win'
        arch            = $env:PROCESSOR_ARCHITECTURE
        captaeInstalled = [bool]$captae
        captaePath      = if ($captae) { [string]$captae } else { '' }
        ytdlpInstalled  = [bool]$ytDlp
        ytdlpPath       = if ($ytDlp) { [string]$ytDlp } else { '' }
        pluginInstalled = [bool]$pluginInstalled
        pluginPath      = if ($pluginInstalled) { [string]$PackageDir } else { '' }
    }
}

function Show-EnvironmentSummary($State) {
    Write-Step 'Detecting local environment'
    Write-Host ("  [OS]     Windows ({0})" -f $State.arch) -ForegroundColor Gray
    if ($State.captaeInstalled) {
        Write-Host ("  [FOUND]  Captae       : {0}" -f $State.captaePath) -ForegroundColor Green
    }
    else {
        Write-Host '  [MISS]   Captae       : Not installed' -ForegroundColor Yellow
    }

    if ($State.ytdlpInstalled) {
        Write-Host ("  [FOUND]  yt-dlp       : {0}" -f $State.ytdlpPath) -ForegroundColor Green
    }
    else {
        Write-Host '  [MISS]   yt-dlp       : Not found' -ForegroundColor Yellow
    }

    if ($State.pluginInstalled) {
        Write-Host ("  [FOUND]  mrds66 plugin: {0}" -f $State.pluginPath) -ForegroundColor Green
    }
    else {
        Write-Host ("  [MISS]   mrds66 plugin: Not installed ({0})" -f $PackageDir) -ForegroundColor Yellow
    }
}

function Open-GuidePage($State) {
    if (-not $PSScriptRoot) {
        Write-Host 'Local HTML page is only available from a downloaded folder.' -ForegroundColor Yellow
        return
    }
    $htmlPath = Join-Path $PSScriptRoot '一键安装.html'
    if (-not (Test-Path -LiteralPath $htmlPath)) {
        Write-Host "Guide page not found: $htmlPath" -ForegroundColor Yellow
        return
    }
    $baseUri = ([System.Uri]$htmlPath).AbsoluteUri
    $query = 'os=win&captae={0}&ytdlp={1}&plugin={2}' -f `
        ($(if ($State.captaeInstalled) { '1' } else { '0' })), `
        ($(if ($State.ytdlpInstalled) { '1' } else { '0' })), `
        ($(if ($State.pluginInstalled) { '1' } else { '0' }))
    Start-Process "$baseUri?$query"
    Write-Host "Opened 一键安装.html with live environment status." -ForegroundColor Green
}

function Install-PluginFiles {
    $source = if ($PSScriptRoot) { Join-Path $PSScriptRoot 'yt_dlp_plugins' } else { '' }
    $isRemote = -not $source -or -not (Test-Path -LiteralPath (Join-Path $source 'extractor\mrds66.py'))
    if ($isRemote) {
        Write-Step 'Fetching plugin files from GitHub'
        $source = Join-Path ([System.IO.Path]::GetTempPath()) ('yt-dlp-mrds66-' + [guid]::NewGuid().ToString('N'))
        foreach ($file in $PluginFiles) {
            $destination = Join-Path $source ($file -replace '/', '\')
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destination) | Out-Null
            Invoke-WebRequest -Uri "$RemoteBase/$file" -OutFile $destination -UseBasicParsing
        }
    }

    Write-Step "Installing shared plugin to $Target"
    New-Item -ItemType Directory -Force -Path $PackageDir | Out-Null
    if (Test-Path -LiteralPath $Target) {
        Remove-Item -Recurse -Force $Target
    }
    Copy-Item -Path $source -Destination $Target -Recurse -Force
    Get-ChildItem -Path $Target -Recurse -Directory -Filter '__pycache__' -ErrorAction SilentlyContinue |
        Remove-Item -Recurse -Force
    if ($isRemote) {
        Remove-Item -Recurse -Force $source -ErrorAction SilentlyContinue
    }
    Write-Host 'Plugin files installed.' -ForegroundColor Green
}

function Install-CaptaeApp {
    Write-Step 'Fetching latest official Captae release metadata'
    try {
        $release = Invoke-RestMethod -Uri $CaptaeReleaseApi -Headers @{ 'User-Agent' = 'yt-dlp-mrds66-installer' } -UseBasicParsing
        $asset = $release.assets | Where-Object { $_.name -match 'x64-setup\.exe$' } | Select-Object -First 1
        if (-not $asset) {
            throw 'No Windows x64-setup.exe asset found in latest release.'
        }
        $installerPath = Join-Path ([System.IO.Path]::GetTempPath()) $asset.name
        Write-Step ("Downloading {0} ..." -f $asset.name)
        Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $installerPath -UseBasicParsing
        Write-Step 'Launching Captae setup wizard (please finish the setup window)...'
        Start-Process -FilePath $installerPath -Wait
        return (Find-Captae)
    }
    catch {
        Write-Host ("Could not auto-download Captae ({0}). Opening official release page..." -f $_.Exception.Message) -ForegroundColor Yellow
        Start-Process $CaptaeReleaseUrl
        return $null
    }
}

function Verify-WithCaptae([string]$CaptaeExe) {
    Write-Step "Verifying through Captae: $CaptaeExe"
    $previousPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $output = & $CaptaeExe probe $ProbeUrl --json 2>&1
    $ErrorActionPreference = $previousPreference
    $text = $output -join "`n"
    if ($text -match '"site"\s*:\s*"Mrds66"') {
        Write-Host 'Verified: Captae recognizes the site (Mrds66).' -ForegroundColor Green
        Write-Host 'If Captae was already open, completely quit it from the tray and reopen it.' -ForegroundColor Gray
        return $true
    }
    Write-Host 'Plugin installed, but Captae did not confirm site recognition.' -ForegroundColor Yellow
    $output | Select-Object -Last 6
    return $false
}

function Verify-WithYtDlp([string]$YtDlpExe) {
    Write-Step "Verifying through yt-dlp: $YtDlpExe"
    $previousPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $output = & $YtDlpExe --verbose --simulate $ProbeUrl 2>&1
    $ErrorActionPreference = $previousPreference
    $text = $output -join "`n"
    if ($text -match 'Mrds66IE') {
        Write-Host 'Verified: yt-dlp loaded plugin Mrds66IE.' -ForegroundColor Green
        return $true
    }
    Write-Host 'Plugin installed, but Mrds66IE did not appear in yt-dlp output.' -ForegroundColor Yellow
    $output | Select-Object -Last 8
    return $false
}

function Select-InteractiveAction($State) {
    $recommended = if (-not $State.captaeInstalled -and -not $State.ytdlpInstalled) {
        '1'
    }
    elseif ($State.captaeInstalled) {
        '2'
    }
    else {
        '3'
    }

    Write-Host ''
    Write-Host 'Please choose an action:' -ForegroundColor White
    $captaeActionLabel = if ($State.captaeInstalled) {
        '1) Reinstall/Update Captae + mrds66 plugin'
    }
    else {
        '1) Install Captae + mrds66 plugin (downloads official Captae setup)'
    }
    Write-Host ("  {0}{1}" -f $captaeActionLabel, $(if ($recommended -eq '1') { ' [Recommended]' } else { '' }))
    Write-Host ("  2) Install / Update Captae plugin only (shared user dir){0}" -f $(if ($recommended -eq '2') { ' [Recommended]' } else { '' }))
    Write-Host ("  3) Install / Update standalone yt-dlp plugin{0}" -f $(if ($recommended -eq '3') { ' [Recommended]' } else { '' }))
    Write-Host '  4) Install shared plugin for both Captae & yt-dlp'
    Write-Host '  5) Open visual guide (一键安装.html) with current detection state'
    Write-Host '  6) Uninstall mrds66 plugin'
    Write-Host '  0) Exit'

    $choice = Read-Host "Enter choice [default: $recommended]"
    if ([string]::IsNullOrWhiteSpace($choice)) { $choice = $recommended }
    switch ($choice.Trim()) {
        '1' { return 'captae-and-plugin' }
        '2' { return 'captae-plugin' }
        '3' { return 'ytdlp-plugin' }
        '4' { return 'all-shared' }
        '5' { return 'open-page' }
        '6' { return 'uninstall' }
        '0' { return 'exit' }
        default {
            Write-Host "Invalid choice '$choice', using recommended option." -ForegroundColor Yellow
            return $(switch ($recommended) {
                '1' { 'captae-and-plugin' }
                '2' { 'captae-plugin' }
                default { 'ytdlp-plugin' }
            })
        }
    }
}

function Invoke-Main {
    $state = Get-EnvironmentState

    if ($CheckJson) {
        $json = $state | ConvertTo-Json -Compress
        try { Set-Clipboard -Value $json } catch { }
        [Console]::WriteLine($json)
        return 0
    }

    if ($Uninstall) {
        $Action = 'uninstall'
    }

    Show-EnvironmentSummary $state

    if ($OpenPage) {
        Open-GuidePage $state
        return 0
    }

    if ($CheckOnly) {
        Write-Host ''
        if (-not $state.captaeInstalled) {
            Write-Host "Tip: Download Captae from $CaptaeReleaseUrl or run .\install.ps1 to install both." -ForegroundColor Gray
        }
        return 0
    }

    if (-not $Action) {
        $isInteractive = $Host.Name -match 'ConsoleHost|Visual Studio Code' -and -not [Console]::IsInputRedirected
        if ($isInteractive) {
            $Action = Select-InteractiveAction $state
        }
        else {
            $Action = 'auto'
        }
    }

    if ($Action -eq 'exit') { return 0 }
    if ($Action -eq 'open-page') { Open-GuidePage $state; return 0 }

    if ($Action -eq 'uninstall') {
        if (Test-Path -LiteralPath $PackageDir) {
            Remove-Item -Recurse -Force $PackageDir
            Write-Host "Removed $PackageDir" -ForegroundColor Green
        }
        else {
            Write-Host "Nothing to remove: $PackageDir does not exist" -ForegroundColor Yellow
        }
        return 0
    }

    if ($Action -eq 'captae-and-plugin' -and -not $state.captaeInstalled) {
        $installedCaptae = Install-CaptaeApp
        if ($installedCaptae) {
            $state.captaeInstalled = $true
            $state.captaePath = $installedCaptae
        }
    }

    Install-PluginFiles

    if ($SkipVerify) {
        Write-Host 'Verification skipped.' -ForegroundColor Green
        return 0
    }

    $ok = $true
    if ($Action -in @('captae-and-plugin', 'captae-plugin', 'all-shared', 'auto')) {
        if ($state.captaeInstalled) {
            $ok = (Verify-WithCaptae $state.captaePath) -and $ok
        }
        elseif ($Action -in @('captae-and-plugin', 'captae-plugin')) {
            Write-Host "Captae not detected yet. Download: $CaptaeReleaseUrl" -ForegroundColor Yellow
        }
    }

    if ($Action -in @('ytdlp-plugin', 'all-shared', 'auto')) {
        if ($state.ytdlpInstalled -and ($Action -ne 'auto' -or -not $state.captaeInstalled)) {
            $ok = (Verify-WithYtDlp $state.ytdlpPath) -and $ok
        }
        elseif ($Action -eq 'ytdlp-plugin' -and -not $state.ytdlpInstalled) {
            Write-Host 'yt-dlp was not found in PATH. Install yt-dlp (e.g. winget install yt-dlp.yt-dlp) and the pre-installed plugin will work automatically.' -ForegroundColor Yellow
        }
    }

    if (-not $state.captaeInstalled -and -not $state.ytdlpInstalled) {
        Write-Host ''
        Write-Host 'Plugin pre-installed to the shared user directory. Next step:' -ForegroundColor Cyan
        Write-Host "  - Install Captae : $CaptaeReleaseUrl" -ForegroundColor Gray
        Write-Host '  - Or install yt-dlp: winget install yt-dlp.yt-dlp' -ForegroundColor Gray
    }

    if ($ok) { return 0 } else { return 1 }
}

$exitCode = Invoke-Main
if ($MyInvocation.MyCommand.Path) {
    exit $exitCode
}
$global:LASTEXITCODE = $exitCode
