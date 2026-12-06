# Auto-detects Windows environment (Captae, standalone yt-dlp, mrds66 plugin),
# launches the local auto-check web wizard (-UI) or interactive CLI menu, and verifies.
#
#   powershell -ExecutionPolicy Bypass -File .\install.ps1 -UI
#   powershell -ExecutionPolicy Bypass -File .\install.ps1
#   powershell -ExecutionPolicy Bypass -File .\install.ps1 -CheckOnly
#   powershell -ExecutionPolicy Bypass -File .\install.ps1 -Action captae-and-plugin

[CmdletBinding()]
param(
    [ValidateSet('', 'auto', 'captae-and-plugin', 'captae-plugin', 'ytdlp-plugin', 'all-shared', 'uninstall')]
    [string]$Action = '',
    [switch]$UI,
    [switch]$NoBrowser,
    [switch]$CheckOnly,
    [switch]$CheckJson,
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
        Write-Step 'Launching Captae setup wizard...'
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
        return @{ ok = $true; message = 'Captae 已成功识别站点 (Mrds66)。若 Captae 原本开着，请从托盘完全退出并重启。' }
    }
    $tail = ($output | Select-Object -Last 6) -join "`n"
    Write-Host 'Plugin installed, but Captae did not confirm site recognition.' -ForegroundColor Yellow
    return @{ ok = $false; message = "插件已安装，但 Captae 校验未确认站点识别：`n$tail" }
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
        return @{ ok = $true; message = 'yt-dlp 已成功加载插件 Mrds66IE。' }
    }
    $tail = ($output | Select-Object -Last 6) -join "`n"
    Write-Host 'Plugin installed, but Mrds66IE did not appear in yt-dlp output.' -ForegroundColor Yellow
    return @{ ok = $false; message = "插件已安装，但 yt-dlp 未输出 Mrds66IE：`n$tail" }
}

function Invoke-ActionPlan([string]$SelectedAction, [switch]$NoInteractive) {
    $logs = New-Object System.Collections.Generic.List[string]
    $state = Get-EnvironmentState

    if ($SelectedAction -eq 'uninstall') {
        if (Test-Path -LiteralPath $PackageDir) {
            Remove-Item -Recurse -Force $PackageDir
            $logs.Add("已删除插件目录：$PackageDir")
            Write-Host "Removed $PackageDir" -ForegroundColor Green
        }
        else {
            $logs.Add("未找到插件目录：$PackageDir（无需清理）")
            Write-Host "Nothing to remove: $PackageDir does not exist" -ForegroundColor Yellow
        }
        return [pscustomobject]@{ ok = $true; logs = @($logs); status = (Get-EnvironmentState) }
    }

    if ($SelectedAction -eq 'captae-and-plugin' -and -not $state.captaeInstalled) {
        $logs.Add('正在从 GitHub 获取最新 Captae 官方安装包并启动安装向导...')
        $installedCaptae = Install-CaptaeApp
        if ($installedCaptae) {
            $state.captaeInstalled = $true
            $state.captaePath = $installedCaptae
            $logs.Add("已安装 Captae：$installedCaptae")
        }
        else {
            $logs.Add("未能自动完成 Captae 安装，已打开官方下载页：$CaptaeReleaseUrl")
        }
    }

    Install-PluginFiles
    $logs.Add("已安装共享插件至：$Target")

    if ($SkipVerify) {
        $logs.Add('已跳过安装后校验。')
        return [pscustomobject]@{ ok = $true; logs = @($logs); status = (Get-EnvironmentState) }
    }

    $ok = $true
    if ($SelectedAction -in @('captae-and-plugin', 'captae-plugin', 'all-shared', 'auto')) {
        if ($state.captaeInstalled) {
            $res = Verify-WithCaptae $state.captaePath
            $logs.Add($res.message)
            if (-not $res.ok) { $ok = $false }
        }
        elseif ($SelectedAction -in @('captae-and-plugin', 'captae-plugin')) {
            $logs.Add("未检测到 Captae，请下载官方版：$CaptaeReleaseUrl")
        }
    }

    if ($SelectedAction -in @('ytdlp-plugin', 'all-shared', 'auto')) {
        if ($state.ytdlpInstalled -and ($SelectedAction -ne 'auto' -or -not $state.captaeInstalled)) {
            $res = Verify-WithYtDlp $state.ytdlpPath
            $logs.Add($res.message)
            if (-not $res.ok) { $ok = $false }
        }
        elseif ($SelectedAction -eq 'ytdlp-plugin' -and -not $state.ytdlpInstalled) {
            $logs.Add('未在 PATH 检测到独立 yt-dlp，插件已预装到共用目录（可通过 winget install yt-dlp.yt-dlp 安装 yt-dlp）。')
        }
    }

    return [pscustomobject]@{ ok = $ok; logs = @($logs); status = (Get-EnvironmentState) }
}

function Send-HttpResponse($Response, [int]$StatusCode, [string]$ContentType, [string]$Body) {
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($Body)
    $Response.StatusCode = $StatusCode
    $Response.ContentType = "$ContentType; charset=utf-8"
    $Response.Headers.Add('Cache-Control', 'no-store')
    $Response.ContentLength64 = $bytes.Length
    $Response.OutputStream.Write($bytes, 0, $bytes.Length)
    $Response.OutputStream.Close()
}

function Start-LocalWebWizard {
    $htmlPath = if ($PSScriptRoot) { Join-Path $PSScriptRoot '一键安装.html' } else { '' }
    if (-not $htmlPath -or -not (Test-Path -LiteralPath $htmlPath)) {
        Write-Host '未找到同目录 一键安装.html，切换为终端交互模式。' -ForegroundColor Yellow
        return $false
    }

    $tcp = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, 0)
    $tcp.Start()
    $port = $tcp.LocalEndpoint.Port
    $tcp.Stop()

    $prefix = "http://127.0.0.1:$port/"
    $http = New-Object System.Net.HttpListener
    $http.Prefixes.Add($prefix)
    $http.Start()

    $token = [guid]::NewGuid().ToString('N')
    Write-Step "Local auto-check server running at $prefix"
    if (-not $NoBrowser) {
        Write-Host 'Opening 一键安装.html in your browser... (Keep this window open until finished)' -ForegroundColor Gray
        Start-Process $prefix
    }

    $running = $true
    $idleDeadline = (Get-Date).AddMinutes(15)
    try {
        while ($running -and (Get-Date) -lt $idleDeadline) {
            $async = $http.BeginGetContext($null, $null)
            while (-not $async.AsyncWaitHandle.WaitOne(500)) {
                if ((Get-Date) -ge $idleDeadline) {
                    $running = $false
                    break
                }
            }
            if (-not $running) { break }

            $ctx = $http.EndGetContext($async)
            $idleDeadline = (Get-Date).AddMinutes(15)
            $req = $ctx.Request
            $res = $ctx.Response
            $path = $req.Url.AbsolutePath

            if ($path -eq '/' -and $req.HttpMethod -eq 'GET') {
                $bootstrap = '<script>window.__MRDS_BOOTSTRAP__=' + (@{ token = $token; status = (Get-EnvironmentState) } | ConvertTo-Json -Compress -Depth 4) + ';</script>'
                $html = [System.IO.File]::ReadAllText($htmlPath, [System.Text.Encoding]::UTF8)
                $html = $html.Replace('</head>', ($bootstrap + "`n</head>"))
                Send-HttpResponse $res 200 'text/html' $html
                continue
            }

            if ($path -like '/api/*') {
                $reqToken = $req.Headers['X-Mrds-Token']
                if ($reqToken -ne $token) {
                    Send-HttpResponse $res 403 'application/json' '{"ok":false,"error":"forbidden"}'
                    continue
                }
                if ($path -eq '/api/status' -and $req.HttpMethod -eq 'GET') {
                    $json = @{ ok = $true; status = (Get-EnvironmentState) } | ConvertTo-Json -Compress -Depth 4
                    Send-HttpResponse $res 200 'application/json' $json
                    continue
                }
                if ($path -eq '/api/run' -and $req.HttpMethod -eq 'POST') {
                    $reader = New-Object System.IO.StreamReader($req.InputStream, [System.Text.Encoding]::UTF8)
                    $body = $reader.ReadToEnd()
                    $reader.Close()
                    $payload = $body | ConvertFrom-Json
                    $plan = [string]$payload.action
                    if ($plan -notin @('auto', 'captae-and-plugin', 'captae-plugin', 'ytdlp-plugin', 'all-shared', 'uninstall')) {
                        Send-HttpResponse $res 400 'application/json' '{"ok":false,"error":"invalid action"}'
                        continue
                    }
                    $result = Invoke-ActionPlan -SelectedAction $plan
                    $json = $result | ConvertTo-Json -Compress -Depth 5
                    Send-HttpResponse $res 200 'application/json' $json
                    continue
                }
                if ($path -eq '/api/shutdown' -and $req.HttpMethod -eq 'POST') {
                    Send-HttpResponse $res 200 'application/json' '{"ok":true}'
                    $running = $false
                    continue
                }
            }

            Send-HttpResponse $res 404 'text/plain' 'Not Found'
        }
    }
    finally {
        $http.Stop()
        $http.Close()
    }
    return $true
}

function Select-InteractiveAction($State) {
    $recommended = if (-not $State.captaeInstalled -and -not $State.ytdlpInstalled) { '1' }
    elseif ($State.captaeInstalled) { '2' }
    else { '3' }

    Write-Host ''
    Write-Host 'Please choose an action:' -ForegroundColor White
    Write-Host ("  1) Install Captae + mrds66 plugin{0}" -f $(if ($recommended -eq '1') { ' [Recommended]' } else { '' }))
    Write-Host ("  2) Install / Update Captae plugin only{0}" -f $(if ($recommended -eq '2') { ' [Recommended]' } else { '' }))
    Write-Host ("  3) Install / Update standalone yt-dlp plugin{0}" -f $(if ($recommended -eq '3') { ' [Recommended]' } else { '' }))
    Write-Host '  4) Install shared plugin for both Captae & yt-dlp'
    Write-Host '  5) Launch 一键安装.html (Auto-Check Web UI)'
    Write-Host '  6) Uninstall mrds66 plugin'
    Write-Host '  0) Exit'

    $choice = Read-Host "Enter choice [default: $recommended]"
    if ([string]::IsNullOrWhiteSpace($choice)) { $choice = $recommended }
    switch ($choice.Trim()) {
        '1' { return 'captae-and-plugin' }
        '2' { return 'captae-plugin' }
        '3' { return 'ytdlp-plugin' }
        '4' { return 'all-shared' }
        '5' { return 'ui' }
        '6' { return 'uninstall' }
        '0' { return 'exit' }
        default { return 'auto' }
    }
}

function Invoke-Main {
    $state = Get-EnvironmentState

    if ($CheckJson) {
        $json = $state | ConvertTo-Json -Compress
        [Console]::WriteLine($json)
        return 0
    }

    if ($Uninstall) { $Action = 'uninstall' }

    Show-EnvironmentSummary $state

    if ($CheckOnly) { return 0 }

    if ($UI) {
        if (Start-LocalWebWizard) { return 0 }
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
    if ($Action -eq 'ui') {
        if (Start-LocalWebWizard) { return 0 }
        $Action = 'auto'
    }

    $res = Invoke-ActionPlan -SelectedAction $Action
    if ($res.ok) { return 0 } else { return 1 }
}

$exitCode = Invoke-Main
if ($MyInvocation.MyCommand.Path) {
    exit $exitCode
}
$global:LASTEXITCODE = $exitCode
