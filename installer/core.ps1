# Core logic shared by the web installer (server.ps1) and the CLI.
#
#   core.ps1 -Action status                       print environment state as JSON
#   core.ps1 -Action install-plugin|install-captae|verify|uninstall [-LogFile path]
#
# When -LogFile is given, progress is written there as machine-readable event lines:
#   PLAN|id=label|id=label     the steps this run will execute (first line)
#   STEP|id|label              a step starts
#   DONE|id|ok/warn/fail|msg   a step ends
#   LOG|text                   free-form detail for the log view
#   END|ok/warn/fail           the run ends
# Without -LogFile the same lines are printed to the console.

[CmdletBinding()]
param(
    [ValidateSet('status', 'install-plugin', 'install-captae', 'verify', 'uninstall')]
    [string]$Action = 'status',
    [string]$LogFile = '',
    [string]$ProbeUrl = 'https://www.mrds66.com/archives/200543/'
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch { }

$CaptaeReleaseApi = 'https://api.github.com/repos/sol1560/Captae/releases/latest'
$RepoRoot = Split-Path $PSScriptRoot -Parent
$SourceDir = Join-Path $RepoRoot 'yt_dlp_plugins'
# MRDS66_PLUGINS_ROOT lets tests redirect the plugin directory away from the real profile.
$PluginsRoot = if ($env:MRDS66_PLUGINS_ROOT) { $env:MRDS66_PLUGINS_ROOT } else { Join-Path $env:APPDATA 'yt-dlp\plugins' }
$PackageDir = Join-Path $PluginsRoot 'yt-dlp-mrds66'
$Target = Join-Path $PackageDir 'yt_dlp_plugins'

$script:Worst = 'ok'

function Get-PluginVersion {
    $pyproject = Join-Path $RepoRoot 'pyproject.toml'
    if (Test-Path -LiteralPath $pyproject) {
        $m = [regex]::Match((Get-Content -LiteralPath $pyproject -Raw -Encoding UTF8), '(?m)^version\s*=\s*"([^"]+)"')
        if ($m.Success) { return $m.Groups[1].Value }
    }
    return '1.0.0'
}

function Emit([string]$Line) {
    $Line = $Line -replace '[\r\n]+', ' '
    if ($LogFile) {
        [IO.File]::AppendAllText($LogFile, $Line + "`n", (New-Object Text.UTF8Encoding($false)))
    }
    else {
        Write-Host $Line
    }
}

function Complete-Step([string]$Id, [string]$Status, [string]$Message) {
    Emit "DONE|$Id|$Status|$Message"
    if ($Status -eq 'fail') { $script:Worst = 'fail' }
    elseif ($Status -eq 'warn' -and $script:Worst -eq 'ok') { $script:Worst = 'warn' }
}

# Runs an executable with a hard timeout and returns its combined output.
function Invoke-Captured([string]$Exe, [string[]]$Arguments, [int]$TimeoutSec = 60) {
    $psi = New-Object Diagnostics.ProcessStartInfo
    $psi.FileName = $Exe
    $psi.Arguments = ($Arguments | ForEach-Object {
            if ($_ -match '[\s"]') { '"' + ($_ -replace '"', '\"') + '"' } else { $_ }
        }) -join ' '
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.StandardOutputEncoding = [Text.Encoding]::UTF8
    $psi.StandardErrorEncoding = [Text.Encoding]::UTF8
    $proc = [Diagnostics.Process]::Start($psi)
    $out = $proc.StandardOutput.ReadToEndAsync()
    $err = $proc.StandardError.ReadToEndAsync()
    if (-not $proc.WaitForExit($TimeoutSec * 1000)) {
        try { $proc.Kill() } catch { }
        return @{ timedOut = $true; text = ''; code = -1 }
    }
    $proc.WaitForExit()
    return @{ timedOut = $false; text = ($out.Result + "`n" + $err.Result); code = $proc.ExitCode }
}

function Find-Captae {
    $candidates = @()
    if ($env:LOCALAPPDATA) {
        $candidates += (Join-Path $env:LOCALAPPDATA 'Captae\captae.exe')
        $candidates += (Join-Path $env:LOCALAPPDATA 'Programs\Captae\captae.exe')
    }
    if ($env:ProgramFiles) { $candidates += (Join-Path $env:ProgramFiles 'Captae\captae.exe') }
    $uninstallKeys = @(
        'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
    )
    foreach ($key in $uninstallKeys) {
        $entries = Get-ItemProperty -Path $key -ErrorAction SilentlyContinue |
            Where-Object { $_.DisplayName -match 'Captae' }
        foreach ($entry in $entries) {
            if ($entry.InstallLocation) {
                $dir = ([string]$entry.InstallLocation).Trim().Trim('"')
                if ($dir) { $candidates += (Join-Path $dir 'captae.exe') }
            }
            if ($entry.DisplayIcon) {
                $icon = (([string]$entry.DisplayIcon) -split ',')[0].Trim().Trim('"')
                if ($icon -match 'captae\.exe$') { $candidates += $icon }
            }
        }
    }
    $command = Get-Command 'captae' -ErrorAction SilentlyContinue
    if ($command) { $candidates += $command.Source }
    $candidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
}

function Find-YtDlp {
    $candidates = @()
    $command = Get-Command 'yt-dlp' -ErrorAction SilentlyContinue
    if ($command) { $candidates += $command.Source }
    if ($env:LOCALAPPDATA) { $candidates += (Join-Path $env:LOCALAPPDATA 'Captae\yt-dlp\yt-dlp.exe') }
    $candidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
}

function Get-EnvState {
    $captae = Find-Captae
    $ytdlp = Find-YtDlp

    $captaeVersion = ''
    $captaeRunning = $false
    if ($captae) {
        try { $captaeVersion = [string](Get-Item -LiteralPath $captae).VersionInfo.ProductVersion } catch { }
        $captaeRunning = [bool](Get-Process -Name 'captae' -ErrorAction SilentlyContinue)
    }

    $ytdlpVersion = ''
    if ($ytdlp) {
        $probe = Invoke-Captured $ytdlp @('--version') 10
        if (-not $probe.timedOut) { $ytdlpVersion = ($probe.text -split "`n")[0].Trim() }
    }

    $installedMain = Join-Path $Target 'extractor\mrds66.py'
    $sourceMain = Join-Path $SourceDir 'extractor\mrds66.py'
    $pluginInstalled = Test-Path -LiteralPath $installedMain
    $pluginCurrent = $false
    if ($pluginInstalled -and (Test-Path -LiteralPath $sourceMain)) {
        $pluginCurrent = (Get-FileHash -LiteralPath $installedMain).Hash -eq (Get-FileHash -LiteralPath $sourceMain).Hash
    }

    [ordered]@{
        os      = 'win'
        arch    = [string]$env:PROCESSOR_ARCHITECTURE
        version = Get-PluginVersion
        captae  = [ordered]@{ installed = [bool]$captae; path = [string]$captae; version = $captaeVersion; running = $captaeRunning }
        ytdlp   = [ordered]@{ installed = [bool]$ytdlp; path = [string]$ytdlp; version = $ytdlpVersion }
        plugin  = [ordered]@{ installed = $pluginInstalled; current = $pluginCurrent; path = $(if ($pluginInstalled) { $PackageDir } else { '' }); targetDir = $PackageDir }
    }
}

function Step-WritePlugin {
    Emit 'STEP|files|写入插件文件'
    try {
        if (-not (Test-Path -LiteralPath (Join-Path $SourceDir 'extractor\mrds66.py'))) {
            throw "找不到插件源文件：$SourceDir"
        }
        New-Item -ItemType Directory -Force -Path $PackageDir | Out-Null
        if (Test-Path -LiteralPath $Target) { Remove-Item -LiteralPath $Target -Recurse -Force }
        Copy-Item -LiteralPath $SourceDir -Destination $Target -Recurse -Force
        Get-ChildItem -LiteralPath $Target -Recurse -Directory -Filter '__pycache__' -ErrorAction SilentlyContinue |
            Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
        Emit "LOG|已写入 $Target"
        Complete-Step 'files' 'ok' '插件文件已写入共用插件目录'
        return $true
    }
    catch {
        Complete-Step 'files' 'fail' $_.Exception.Message
        return $false
    }
}

function Step-VerifyCaptae([string]$Exe) {
    Emit 'STEP|verify-captae|验证 Captae 能识别每日大赛'
    Emit 'LOG|正在调用 captae probe 测试解析 mrds66.com…'
    $r = Invoke-Captured $Exe @('probe', $ProbeUrl, '--json') 90
    if ($r.timedOut) {
        Complete-Step 'verify-captae' 'warn' '验证超时（网络较慢），重启 Captae 后可再试'
    }
    elseif ($r.text -match '"site"\s*:\s*"Mrds66"') {
        Complete-Step 'verify-captae' 'ok' 'Captae 已成功识别站点 Mrds66'
    }
    else {
        ($r.text -split "`n" | Where-Object { $_.Trim() } | Select-Object -Last 4) | ForEach-Object { Emit "LOG|$_" }
        Complete-Step 'verify-captae' 'warn' '插件已装好，但 Captae 暂未确认识别；点击下方「重启 Captae」后再试'
    }
}

function Step-VerifyYtDlp([string]$Exe) {
    Emit 'STEP|verify-ytdlp|验证 yt-dlp 已加载插件'
    Emit 'LOG|正在调用 yt-dlp --verbose --simulate 检测提取器…'
    $r = Invoke-Captured $Exe @('--verbose', '--simulate', $ProbeUrl) 90
    if ($r.timedOut) {
        Complete-Step 'verify-ytdlp' 'warn' '验证超时（网络较慢），可稍后自行再试'
    }
    elseif ($r.text -match 'Mrds66IE') {
        Complete-Step 'verify-ytdlp' 'ok' 'yt-dlp 已成功加载 Mrds66IE'
    }
    else {
        ($r.text -split "`n" | Where-Object { $_.Trim() } | Select-Object -Last 4) | ForEach-Object { Emit "LOG|$_" }
        Complete-Step 'verify-ytdlp' 'warn' 'yt-dlp 输出中没有 Mrds66IE，请检查是否同时用 pip 装了旧版本'
    }
}

function Step-InstallCaptae {
    Emit 'STEP|captae-download|下载并校验 Captae 官方安装包'
    $dir = Join-Path ([IO.Path]::GetTempPath()) ('mrds66-captae-' + [guid]::NewGuid().ToString('N'))
    $exe = ''
    try {
        try {
            Emit 'LOG|正在从 GitHub 获取 Captae 最新版本信息…'
            $release = Invoke-RestMethod -Uri $CaptaeReleaseApi -Headers @{ 'User-Agent' = 'yt-dlp-mrds66-installer' }
            $asset = $release.assets | Where-Object { $_.name -match '_x64-setup\.exe$' } | Select-Object -First 1
            $sums = $release.assets | Where-Object { $_.name -eq 'SHA256SUMS.txt' } | Select-Object -First 1
            if (-not $asset) { throw '最新发布里没有 Windows x64 安装包' }
            if (-not $sums) { throw '最新发布里缺少 SHA256SUMS.txt，无法校验安装包完整性' }
            New-Item -ItemType Directory -Force -Path $dir | Out-Null
            $exe = Join-Path $dir $asset.name
            Emit "LOG|正在下载 Captae $($release.tag_name)（$($asset.name)）…"
            Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $exe -UseBasicParsing
            Emit 'LOG|下载完成，正在核对官方 SHA256 校验值…'
            $sumText = (Invoke-WebRequest -Uri $sums.browser_download_url -UseBasicParsing).Content
            if ($sumText -is [byte[]]) { $sumText = [Text.Encoding]::UTF8.GetString($sumText) }
            $line = ($sumText -split "`n") | Where-Object { $_ -match [regex]::Escape($asset.name) } | Select-Object -First 1
            if (-not $line) { throw 'SHA256SUMS.txt 里没有这个安装包的校验值' }
            $expected = ($line.Trim() -split '\s+')[0].ToLower()
            $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $exe).Hash.ToLower()
            if ($expected -ne $actual) { throw 'SHA256 校验失败，已放弃安装（文件可能损坏或被篡改）' }
            Complete-Step 'captae-download' 'ok' "已下载 $($release.tag_name) 并通过 SHA256 校验"
        }
        catch {
            Complete-Step 'captae-download' 'fail' $_.Exception.Message
            return $false
        }

        Emit 'STEP|captae-setup|运行 Captae 安装程序'
        try {
            Emit 'LOG|请在弹出的安装向导中点「下一步」完成安装（若出现蓝色 SmartScreen 提示，点「更多信息」→「仍要运行」）'
            Start-Process -FilePath $exe -Wait | Out-Null
            $found = Find-Captae
            if (-not $found) { throw '没有检测到 Captae，可能中途取消了安装' }
            Complete-Step 'captae-setup' 'ok' "Captae 已安装：$found"
            return $true
        }
        catch {
            Complete-Step 'captae-setup' 'fail' $_.Exception.Message
            return $false
        }
    }
    finally {
        if (Test-Path -LiteralPath $dir) {
            Remove-Item -LiteralPath $dir -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}

function Invoke-Main {
    if ($Action -eq 'status') {
        [Console]::Out.WriteLine((Get-EnvState | ConvertTo-Json -Depth 5))
        return 0
    }

    if ($Action -eq 'uninstall') {
        Emit 'PLAN|remove=移除每日大赛插件'
        Emit 'STEP|remove|移除每日大赛插件'
        try {
            if (Test-Path -LiteralPath $PackageDir) {
                Remove-Item -LiteralPath $PackageDir -Recurse -Force
                Complete-Step 'remove' 'ok' '插件已移除，Captae 和 yt-dlp 本体不受影响'
            }
            else {
                Complete-Step 'remove' 'ok' '插件本来就没有安装'
            }
        }
        catch { Complete-Step 'remove' 'fail' $_.Exception.Message }
        Emit "END|$script:Worst"
        return 0
    }

    $state = Get-EnvState

    if ($Action -eq 'verify') {
        $plan = New-Object Collections.Generic.List[string]
        $plan.Add('check-files=检查插件文件完整性')
        if ($state.captae.installed) { $plan.Add('verify-captae=验证 Captae 能识别每日大赛') }
        if ($state.ytdlp.installed) { $plan.Add('verify-ytdlp=验证 yt-dlp 已加载插件') }
        Emit ('PLAN|' + ($plan -join '|'))

        Emit 'STEP|check-files|检查插件文件完整性'
        if (-not $state.plugin.installed) {
            Complete-Step 'check-files' 'fail' '尚未安装插件，请先返回首页执行安装'
            Emit 'END|fail'
            return 0
        }
        elseif (-not $state.plugin.current) {
            Complete-Step 'check-files' 'warn' '检测到已安装的插件不是最新版本，建议返回首页一键更新'
        }
        else {
            Complete-Step 'check-files' 'ok' '插件文件完整且为最新版本'
        }
        if ($state.captae.installed) { Step-VerifyCaptae $state.captae.path }
        if ($state.ytdlp.installed) { Step-VerifyYtDlp $state.ytdlp.path }
        Emit "END|$script:Worst"
        return 0
    }

    $plan = New-Object Collections.Generic.List[string]
    if ($Action -eq 'install-captae') {
        $plan.Add('captae-download=下载并校验 Captae 官方安装包')
        $plan.Add('captae-setup=运行 Captae 安装程序')
    }
    $plan.Add('files=写入插件文件')
    if ($Action -eq 'install-captae' -or $state.captae.installed) { $plan.Add('verify-captae=验证 Captae 能识别每日大赛') }
    if ($state.ytdlp.installed) { $plan.Add('verify-ytdlp=验证 yt-dlp 已加载插件') }
    Emit ('PLAN|' + ($plan -join '|'))

    $captaePath = $state.captae.path
    if ($Action -eq 'install-captae') {
        if (-not (Step-InstallCaptae)) { Emit 'END|fail'; return 0 }
        $captaePath = [string](Find-Captae)
    }

    if (-not (Step-WritePlugin)) { Emit 'END|fail'; return 0 }
    if ($captaePath) { Step-VerifyCaptae $captaePath }
    if ($state.ytdlp.installed) { Step-VerifyYtDlp $state.ytdlp.path }
    if (-not $captaePath -and -not $state.ytdlp.installed) {
        Emit 'LOG|没检测到 Captae 或 yt-dlp：插件已预装到共用目录，之后安装它们会自动生效'
    }
    Emit "END|$script:Worst"
    return 0
}

if ($MyInvocation.InvocationName -ne '.') {
    Invoke-Main | Out-Null
    exit 0
}
