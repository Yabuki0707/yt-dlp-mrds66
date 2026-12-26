# mrds66 安装器核心逻辑（Windows PowerShell 5.1 兼容）
# 被 一键安装.bat 直接调用，也被 server.ps1 点源加载（只加载函数，不执行 main）。
[CmdletBinding()]
param(
    [ValidateSet('status', 'install-plugin', 'install-captae', 'verify', 'uninstall')]
    [string]$Action = 'status',
    [string]$ProbeUrl = '',
    [string]$SourceDir = '',
    [string]$LogFile = '',
    [switch]$SkipOnlineVerify
)

$ErrorActionPreference = 'Stop'
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $SourceDir) { $SourceDir = Join-Path (Split-Path -Parent $Here) 'yt_dlp_plugins' }

function Get-PluginsRoot {
    if ($env:MRDS66_PLUGINS_ROOT) { return $env:MRDS66_PLUGINS_ROOT }
    return (Join-Path $env:APPDATA 'yt-dlp\plugins')
}
$PluginsRoot = Get-PluginsRoot
$PackageDir = Join-Path $PluginsRoot 'yt-dlp-mrds66'
$Target = Join-Path $PackageDir 'yt_dlp_plugins'

$script:Worst = 'ok'

function Get-PluginVersion {
    $pyproject = Join-Path (Split-Path -Parent $Here) 'pyproject.toml'
    if (Test-Path -LiteralPath $pyproject) {
        $m = [regex]::Match((Get-Content -LiteralPath $pyproject -Raw -Encoding UTF8), '(?m)^version\s*=\s*"([^"]+)"')
        if ($m.Success) { return $m.Groups[1].Value }
    }
    return '1.0.1'
}

function Get-ProbeUrls {
    if ($ProbeUrl -and $ProbeUrl.Trim()) { return @($ProbeUrl.Trim()) }
    if ($env:MRDS66_PROBE_URLS -and $env:MRDS66_PROBE_URLS.Trim()) {
        $list = @($env:MRDS66_PROBE_URLS.Split(',') | ForEach-Object { $_.Trim() } | Where-Object { $_ })
        if ($list.Count -gt 0) { return $list }
    }
    if ($env:MRDS66_PROBE_URL -and $env:MRDS66_PROBE_URL.Trim()) { return @($env:MRDS66_PROBE_URL.Trim()) }
    return @(
        'https://www.mrds66.com/archives/200543/',
        'https://bean.crkgmdsbd.cc/archives/193439/'
    )
}

function Write-Log([string]$Text) {
    $clean = ($Text -replace "`r", ' ' -replace "`n", ' ')
    if ($LogFile) {
        [IO.File]::AppendAllText($LogFile, $clean + "`r`n", (New-Object Text.UTF8Encoding($false)))
    } else {
        [Console]::Out.WriteLine($clean)
    }
}

function Emit-Step([string]$Id, [string]$Label) { Write-Log "STEP|$Id|$Label" }
function Emit-Done([string]$Id, [string]$Status, [string]$Msg) {
    Write-Log "DONE|$Id|$Status|$Msg"
    if ($Status -eq 'fail') { $script:Worst = 'fail' }
    elseif ($Status -eq 'warn' -and $script:Worst -eq 'ok') { $script:Worst = 'warn' }
}

function Complete-Step([string]$Id, [string]$Status, [string]$Msg) {
    Emit-Done $Id $Status $Msg
}

function ConvertTo-NativeArg([string]$Arg) {
    if ($Arg -notmatch '[\s"]') { return $Arg }
    return '"' + ($Arg -replace '"', '\"') + '"'
}

function Read-BytesWithFallback([byte[]]$Bytes) {
    if (-not $Bytes -or $Bytes.Length -eq 0) { return '' }
    try {
        $strict = New-Object Text.UTF8Encoding($false, $true)
        return $strict.GetString($Bytes)
    } catch {
        try {
            $cp = [Globalization.CultureInfo]::CurrentCulture.TextInfo.OEMCodePage
            if (-not $cp) { $cp = 936 }
            return [Text.Encoding]::GetEncoding([int]$cp).GetString($Bytes)
        } catch {
            return [Text.Encoding]::UTF8.GetString($Bytes)
        }
    }
}

# 统一捕获外部命令输出：字节流读取避免 4KB 管道死锁；严格 UTF-8 失败回退系统 OEM 编码解决中文乱码。
function Invoke-Captured([string]$FilePath, [string[]]$Arguments = @(), [int]$TimeoutSec = 60) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $FilePath
    $psi.Arguments = (($Arguments | ForEach-Object { ConvertTo-NativeArg ([string]$_) }) -join ' ')
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.StandardOutputEncoding = [Text.Encoding]::UTF8
    $psi.StandardErrorEncoding = [Text.Encoding]::UTF8
    try {
        $psi.EnvironmentVariables['PYTHONUTF8'] = '1'
        $psi.EnvironmentVariables['PYTHONIOENCODING'] = 'utf-8'
    } catch { }

    $proc = New-Object System.Diagnostics.Process
    $proc.StartInfo = $psi
    $outBuf = New-Object IO.MemoryStream
    $errBuf = New-Object IO.MemoryStream
    try {
        [void]$proc.Start()
        $tOut = $proc.StandardOutput.BaseStream.CopyToAsync($outBuf)
        $tErr = $proc.StandardError.BaseStream.CopyToAsync($errBuf)
        $exited = $proc.WaitForExit($TimeoutSec * 1000)
        if (-not $exited) {
            try {
                # 杀整个进程树，避免子进程残留（兼容 Windows PowerShell 5.1）
                $null = & taskkill.exe /PID $proc.Id /T /F 2>&1
            } catch {
                try { $proc.Kill() } catch { }
            }
            try { [void]$proc.WaitForExit(5000) } catch { }
            return @{ timedOut = $true; code = -1; text = '' }
        }
        try { [void][Threading.Tasks.Task]::WaitAll(@($tOut, $tErr), 5000) } catch { }
        $outBytes = $outBuf.ToArray()
        $errBytes = $errBuf.ToArray()
        $sep = New-Object byte[] 1
        $sep[0] = 10
        $combined = @($outBytes) + @($sep) + @($errBytes)
        $outText = Read-BytesWithFallback ([byte[]]$combined)
        return @{ timedOut = $false; code = $proc.ExitCode; text = $outText }
    } finally {
        $outBuf.Dispose()
        $errBuf.Dispose()
        $proc.Dispose()
    }
}

function Get-CaptaeUninstallInfos {
    $paths = @(
        'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
    )
    $items = @()
    foreach ($p in $paths) {
        $items += @(Get-ItemProperty $p -ErrorAction SilentlyContinue | Where-Object {
            $_.DisplayName -and $_.DisplayName.ToLower().Contains('captae')
        })
    }
    return $items
}

# 桌面 GUI：captae-desktop.exe
function Find-CaptaeGui {
    $local = $env:LOCALAPPDATA
    $candidates = @()
    if ($local) {
        $candidates += (Join-Path $local 'Captae\captae-desktop.exe')
        $candidates += (Join-Path $local 'Programs\Captae\captae-desktop.exe')
    }
    foreach ($u in @(Get-CaptaeUninstallInfos)) {
        $loc = ([string]$u.InstallLocation).Trim().Trim('"')
        if ($loc) { $candidates += (Join-Path $loc 'captae-desktop.exe') }
        $icon = ([string]$u.DisplayIcon).Trim().Trim('"').Split(',')[0].Trim()
        if ($icon.ToLower().EndsWith('captae-desktop.exe')) { $candidates += $icon }
    }
    if ($env:ProgramFiles) { $candidates += (Join-Path $env:ProgramFiles 'Captae\captae-desktop.exe') }
    foreach ($c in $candidates) {
        if ($c -and (Test-Path -LiteralPath $c -PathType Leaf)) { return $c }
    }
    $cmd = @(Get-Command 'captae-desktop.exe' -All -ErrorAction SilentlyContinue) | Where-Object { $_.Name -eq 'captae-desktop.exe' } | Select-Object -First 1
    if ($cmd -and $cmd.Source) { return $cmd.Source }
    return ''
}

# 命令行 sidecar：captae.exe（供 probe 使用，绝不能当作桌面 GUI 杀或启动）
function Find-CaptaeCli {
    $local = $env:LOCALAPPDATA
    $candidates = @()
    if ($local) {
        $candidates += (Join-Path $local 'Captae\captae.exe')
        $candidates += (Join-Path $local 'Programs\Captae\captae.exe')
    }
    foreach ($u in @(Get-CaptaeUninstallInfos)) {
        $loc = ([string]$u.InstallLocation).Trim().Trim('"')
        if ($loc) { $candidates += (Join-Path $loc 'captae.exe') }
    }
    if ($env:ProgramFiles) { $candidates += (Join-Path $env:ProgramFiles 'Captae\captae.exe') }
    foreach ($c in $candidates) {
        if ($c -and (Test-Path -LiteralPath $c -PathType Leaf)) { return $c }
    }
    $cmd = @(Get-Command 'captae.exe' -All -ErrorAction SilentlyContinue) | Where-Object { $_.Name -eq 'captae.exe' } | Select-Object -First 1
    if ($cmd -and $cmd.Source) { return $cmd.Source }
    return ''
}

function Find-Captae { return (Find-CaptaeCli) }

function Test-CaptaeGuiRunning {
    $p = @(Get-Process -Name 'captae-desktop' -ErrorAction SilentlyContinue)
    return ($p.Count -gt 0)
}

function Stop-CaptaeGui([int]$TimeoutSec = 8) {
    if (-not (Test-CaptaeGuiRunning)) { return $true }
    # 先优雅关闭 GUI 主窗口
    foreach ($p in @(Get-Process -Name 'captae-desktop' -ErrorAction SilentlyContinue)) {
        try { if ($p.MainWindowHandle -ne 0) { [void]$p.CloseMainWindow() } } catch { }
    }
    $deadline = (Get-Date).AddSeconds([Math]::Min(3, $TimeoutSec))
    while ((Get-Date) -lt $deadline -and (Test-CaptaeGuiRunning)) {
        Start-Sleep -Milliseconds 200
    }
    # 仍存活则只按 GUI 进程名结束；绝不杀 CLI sidecar（native-host/MCP）
    foreach ($p in @(Get-Process -Name 'captae-desktop' -ErrorAction SilentlyContinue)) {
        try { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue } catch { }
    }
    $finalDeadline = (Get-Date).AddSeconds([Math]::Max(1, $TimeoutSec - 3))
    while ((Get-Date) -lt $finalDeadline -and (Test-CaptaeGuiRunning)) {
        Start-Sleep -Milliseconds 200
    }
    return (-not (Test-CaptaeGuiRunning))
}

function Start-CaptaeDesktop([bool]$Restart = $false, [int]$WaitSeconds = 10) {
    $gui = Find-CaptaeGui
    if (-not $gui) {
        return @{ ok = $false; error = '未找到 Captae 桌面主程序（captae-desktop），请先安装 Captae 桌面端' }
    }
    $running = Test-CaptaeGuiRunning
    if ($running -and -not $Restart) { return @{ ok = $true; error = '' } }
    if ($Restart -and $running) {
        if (-not (Stop-CaptaeGui 8)) {
            return @{ ok = $false; error = '结束 Captae 桌面进程超时，请从系统托盘手动退出后重试' }
        }
    }
    try {
        Start-Process -FilePath $gui -WorkingDirectory (Split-Path -Parent $gui) | Out-Null
    } catch {
        return @{ ok = $false; error = ('启动 Captae 桌面端失败：' + $_.Exception.Message) }
    }
    $deadline = (Get-Date).AddSeconds($WaitSeconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-CaptaeGuiRunning) { return @{ ok = $true; error = '' } }
        Start-Sleep -Milliseconds 250
    }
    return @{ ok = $false; error = '已发出启动命令，但未检测到 Captae 桌面进程（captae-desktop）在运行' }
}

function Get-YtDlpPaths {
    $list = @()
    $cmd = @(Get-Command yt-dlp -All -ErrorAction SilentlyContinue) | Where-Object {
        $_.Source -and $_.Source.ToLower().EndsWith('.exe')
    } | ForEach-Object { $_.Source }
    $list += @($cmd)

    # Captae 自动更新引擎（DesktopRunner 实际优先使用的一份）与包内附带引擎
    $local = $env:LOCALAPPDATA
    if ($local) {
        $engineRoot = Join-Path $local 'Captae\data\engines\yt-dlp'
        if (Test-Path -LiteralPath $engineRoot) {
            $engines = @(Get-ChildItem -LiteralPath $engineRoot -Filter 'yt-dlp.exe' -Recurse -ErrorAction SilentlyContinue |
                Sort-Object { $_.LastWriteTimeUtc } -Descending | ForEach-Object { $_.FullName })
            $list += $engines
        }
        $bundled = Join-Path $local 'Captae\yt-dlp\yt-dlp.exe'
        if (Test-Path -LiteralPath $bundled) { $list += $bundled }
    }
    $seen = @{}
    $result = @()
    foreach ($p in $list) {
        if (-not $seen.ContainsKey($p.ToLower())) {
            $seen[$p.ToLower()] = $true
            $result += $p
        }
    }
    return @($result)
}

function Find-YtDlp {
    $all = @(Get-YtDlpPaths)
    if ($all.Count -gt 0) { return $all[0] }
    return ''
}

function Get-FileHashSha([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return '' }
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $stream = [System.IO.File]::Open($Path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::Read)
    try {
        return ([System.BitConverter]::ToString($sha.ComputeHash($stream))).Replace('-', '').ToLower()
    } finally {
        $stream.Dispose()
        $sha.Dispose()
    }
}

function Get-EnvState {
    $gui = Find-CaptaeGui
    $cli = Find-CaptaeCli
    $guiRunning = Test-CaptaeGuiRunning

    $captaeVer = ''
    if ($gui) {
        try { $captaeVer = [string](Get-Item -LiteralPath $gui).VersionInfo.ProductVersion } catch { }
        if (-not $captaeVer) {
            $u = @(Get-CaptaeUninstallInfos | Select-Object -First 1)
            if ($u.Count -gt 0) { $captaeVer = [string]$u[0].DisplayVersion }
        }
    }

    $ytdlpPaths = @(Get-YtDlpPaths)
    $ytdlp = if ($ytdlpPaths.Count -gt 0) { $ytdlpPaths[0] } else { '' }
    $ytdlpVer = ''
    if ($ytdlp) {
        $v = Invoke-Captured $ytdlp @('--version') 10
        if (-not $v.timedOut -and $v.code -eq 0) { $ytdlpVer = ($v.text.Trim() -split "`r?`n")[0].Trim() }
    }

    $pluginInstalled = Test-Path -LiteralPath (Join-Path $Target 'extractor\mrds66.py')
    $pluginCurrent = $false
    if ($pluginInstalled) {
        $h1 = Get-FileHashSha (Join-Path $Target 'extractor\mrds66.py')
        $h2 = Get-FileHashSha (Join-Path $SourceDir 'extractor\mrds66.py')
        $h3 = Get-FileHashSha (Join-Path $Target 'extractor\_mrds_parser.py')
        $h4 = Get-FileHashSha (Join-Path $SourceDir 'extractor\_mrds_parser.py')
        $pluginCurrent = ($h1 -and $h1 -eq $h2 -and $h3 -and $h3 -eq $h4)
    }

    return [ordered]@{
        os      = 'win'
        arch    = $env:PROCESSOR_ARCHITECTURE
        version = Get-PluginVersion
        captae   = [ordered]@{
            installed = [bool]$gui
            path      = $gui
            guiPath   = $gui
            cliPath   = $cli
            version   = $captaeVer
            running   = [bool]$guiRunning
        }
        ytdlp   = [ordered]@{
            installed = [bool]$ytdlp
            path      = $ytdlp
            paths     = $ytdlpPaths
            version   = $ytdlpVer
        }
        plugin  = [ordered]@{
            installed = [bool]$pluginInstalled
            current   = [bool]$pluginCurrent
            path      = $(if ($pluginInstalled) { $PackageDir } else { '' })
            targetDir = $PackageDir
        }
    }
}

function Step-WritePlugin {
    Emit-Step 'files' '写入插件文件'
    try {
        if (-not (Test-Path -LiteralPath (Join-Path $SourceDir 'extractor\mrds66.py'))) {
            throw "找不到插件源文件：$SourceDir"
        }
        New-Item -ItemType Directory -Force -Path $PackageDir | Out-Null
        if (Test-Path -LiteralPath $Target) { Remove-Item -LiteralPath $Target -Recurse -Force }
        Copy-Item -LiteralPath $SourceDir -Destination $Target -Recurse -Force
        Get-ChildItem -LiteralPath $Target -Recurse -Directory -Filter '__pycache__' -ErrorAction SilentlyContinue |
            Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
        Complete-Step 'files' 'ok' '插件文件已写入共用插件目录'
        return $true
    } catch {
        Complete-Step 'files' 'fail' $_.Exception.Message
        return $false
    }
}

function Step-VerifyCaptae([string]$CliExe) {
    Emit-Step 'verify-captae' '验证 Captae 能识别目标页面'
    if (-not $CliExe -or -not (Test-Path -LiteralPath $CliExe -PathType Leaf)) {
        Complete-Step 'verify-captae' 'warn' '未找到 Captae 命令行 probe 组件，请直接点「立即打开 Captae」在桌面端测试链接'
        return
    }
    $urls = @(Get-ProbeUrls)
    $errs = @()
    foreach ($u in $urls) {
        Write-Log "LOG|正在用 Captae CLI probe 测试：$u"
        $r = Invoke-Captured $CliExe @('probe', $u, '--json') 90
        if ($r.timedOut) {
            $errs += "$u 超时"
            Write-Log "LOG|probe 超时：$u"
            continue
        }
        if ($r.text -match '"site"\s*:\s*"Mrds66"') {
            Complete-Step 'verify-captae' 'ok' "Captae 已成功识别目标页面（$u）"
            return
        }
        $line = @($r.text -split "`r?`n" | Where-Object { $_ -and $_ -notmatch '"site"' } | Select-Object -Last 1)
        $tail = if ($line.Count -gt 0) { $line[0] } else { "退出码 $($r.code)" }
        if ($tail.Length -gt 160) { $tail = $tail.Substring(0, 160) }
        $errs += "$u：$tail"
        Write-Log "LOG|$u 未返回 Mrds66 识别结果（$tail）"
    }
    Complete-Step 'verify-captae' 'warn' '插件已写入，但测试链接暂时未能识别（可能是测试域名失效或当前网络返回 403/503）。可在安装器填入当前能打开的链接再测，或直接在 Captae 桌面端粘贴新链接'
}

function Step-VerifyYtDlp([string[]]$YtDlpList) {
    Emit-Step 'verify-ytdlp' '验证 yt-dlp 已加载插件'
    $paths = @($YtDlpList | Where-Object { $_ } | Select-Object -Unique)
    if ($paths.Count -eq 0) { return }
    $urls = @(Get-ProbeUrls)
    $loadedOnly = @()
    $notLoaded = @()

    foreach ($exe in $paths) {
        $label = $exe
        $verRes = Invoke-Captured $exe @('--version') 10
        if (-not $verRes.timedOut -and $verRes.code -eq 0 -and $verRes.text.Trim()) {
            $label = "$($verRes.text.Trim() -split "`r?`n")[0] ($exe)"
        }
        Write-Log "LOG|检查 yt-dlp 引擎：$label"
        $okThis = $false
        foreach ($u in $urls) {
            $cmdArgs = @('--no-update', '--encoding', 'utf-8', '--no-warnings', '--skip-download', '--dump-single-json', $u)
            $r = Invoke-Captured $exe $cmdArgs 90
            if (-not $r.timedOut -and $r.code -eq 0 -and $r.text -match '"extractor_key"\s*:\s*"Mrds66"') {
                Write-Log "LOG|成功识别：$u"
                $okThis = $true
                break
            }
            Write-Log "LOG|$u 本次未返回 Mrds66（退出码 $($r.code)$(if ($r.timedOut) { '，超时' } else { '' })）"
        }
        if ($okThis) { continue }

        # 区分「插件已加载但站点/网络拦截」与「这个 yt-dlp 根本没加载插件」
        $probeCheckUrl = $urls[0]
        $verbose = Invoke-Captured $exe @('--no-update', '--encoding', 'utf-8', '--verbose', '--simulate', $probeCheckUrl) 30
        if (-not $verbose.timedOut -and $verbose.text -match 'Mrds66IE') {
            $loadedOnly += $label
        } else {
            $notLoaded += $label
        }
    }

    if ($notLoaded.Count -gt 0) {
        Complete-Step 'verify-ytdlp' 'warn' ("有 $($notLoaded.Count) 个 yt-dlp 未确认加载插件（其余引擎已加载）。未加载项：$($notLoaded[0])；如使用 pip 安装版可在目标链接加 --plugin-dirs 或运行本安装器复检")
    } elseif ($loadedOnly.Count -gt 0) {
        Complete-Step 'verify-ytdlp' 'warn' '已确认 yt-dlp 加载了 Mrds66IE（插件目录读取正常），但当前测试链接暂未返回可播放流（测试域名可能失效或网络 403/503）。可在下方输入当前可用的链接再测'
    } else {
        Complete-Step 'verify-ytdlp' 'ok' "所有 $($paths.Count) 个 yt-dlp 引擎均已加载并成功解析目标页面"
    }
}

function Step-InstallCaptae {
    Emit-Step 'captae-install' '下载并安装 Captae 桌面版'
    $arch = $env:PROCESSOR_ARCHITECTURE
    if ($arch -ne 'AMD64') {
        Complete-Step 'captae-install' 'fail' "当前 CPU 架构为 $arch，本安装器仅自动安装 x64 桌面版"
        return @{ proceed = $false; installed = $false }
    }
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Write-Log 'LOG|正在从 GitHub 获取 Captae 最新版本信息…'
        $headers = @{ 'User-Agent' = 'yt-dlp-mrds66-installer'; 'Accept' = 'application/vnd.github+json' }
        $rel = Invoke-RestMethod -Uri 'https://api.github.com/repos/sol1560/Captae/releases/latest' -Headers $headers -TimeoutSec 30
        $asset = $rel.assets | Where-Object { $_.name -match '_x64-setup\.exe$' } | Select-Object -First 1
        if (-not $asset) { throw '最新 Captae 发布里没有找到 Windows x64 安装包' }
        $sumsAsset = $rel.assets | Where-Object { $_.name -eq 'SHA256SUMS.txt' } | Select-Object -First 1
        if (-not $sumsAsset) { throw '最新发布里缺少 SHA256SUMS.txt，无法校验安装包完整性' }

        $tmp = Join-Path ([IO.Path]::GetTempPath()) ('mrds66-captae-' + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Force -Path $tmp | Out-Null
        $exe = Join-Path $tmp $asset.name
        $sumsFile = Join-Path $tmp 'SHA256SUMS.txt'
        Write-Log "LOG|正在下载 Captae $($rel.tag_name)（$($asset.name)）…"
        Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $exe -Headers @{ 'User-Agent' = 'yt-dlp-mrds66-installer' } -TimeoutSec 300 -UseBasicParsing
        Invoke-WebRequest -Uri $sumsAsset.browser_download_url -OutFile $sumsFile -Headers @{ 'User-Agent' = 'yt-dlp-mrds66-installer' } -TimeoutSec 60 -UseBasicParsing

        Write-Log 'LOG|正在核对官方 SHA256 校验值…'
        $expected = $null
        foreach ($line in (Get-Content -LiteralPath $sumsFile -Encoding UTF8)) {
            $tokens = @($line.Trim() -split '\s+' | Where-Object { $_ })
            if ($tokens.Count -ge 2) {
                $fname = $tokens[-1].TrimStart('*')
                if ($fname -ceq $asset.name -and $tokens[0] -match '^[0-9a-fA-F]{64}$') { $expected = $tokens[0].ToLower(); break }
            }
        }
        if (-not $expected) {
            Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
            throw 'SHA256SUMS.txt 中未找到该安装包对应的校验值'
        }
        $actual = Get-FileHashSha $exe
        if ($actual -ne $expected) {
            Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
            throw 'SHA256 校验失败，已删除下载文件'
        }
        Write-Log 'LOG|SHA256 校验通过，正在启动官方安装向导…'
        Start-Process -FilePath $exe -Wait | Out-Null
        Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue

        $gui = Find-CaptaeGui
        if ($gui) {
            Complete-Step 'captae-install' 'ok' 'Captae 桌面版已安装完成'
            return @{ proceed = $true; installed = $true }
        }
        Complete-Step 'captae-install' 'warn' '未检测到 Captae 桌面主程序安装完成（可能取消了安装向导）；仍将继续写入插件供 yt-dlp 使用'
        return @{ proceed = $true; installed = $false }
    } catch {
        Complete-Step 'captae-install' 'fail' $_.Exception.Message
        return @{ proceed = $false; installed = $false }
    }
}

function Invoke-Main {
    $SourceDir = $script:SourceDir
    if (-not $SourceDir) { $SourceDir = $SourceDir }

    if ($Action -eq 'status') {
        $state = Get-EnvState
        Write-Output ($state | ConvertTo-Json -Depth 6)
        return
    }

    if ($Action -eq 'uninstall') {
        Write-Log 'PLAN|remove=移除每日大赛插件'
        Emit-Step 'remove' '移除每日大赛插件'
        try {
            if (Test-Path -LiteralPath $PackageDir) {
                Remove-Item -LiteralPath $PackageDir -Recurse -Force
                Complete-Step 'remove' 'ok' '插件已移除，Captae 和 yt-dlp 本体不受影响'
            } else {
                Complete-Step 'remove' 'ok' '插件本来就没有安装'
            }
        } catch {
            Complete-Step 'remove' 'fail' $_.Exception.Message
        }
        Write-Log "END|$script:Worst"
        if ($script:Worst -eq 'fail') { exit 1 }
        exit 0
    }

    $state = Get-EnvState
    $ytdlpList = @($state.ytdlp.paths)
    $skipVerify = ([bool]$SkipOnlineVerify -or $env:MRDS66_SKIP_ONLINE_VERIFY -eq '1')

    if ($Action -eq 'verify') {
        if ($skipVerify) {
            Write-Log 'PLAN|check-files=检查插件文件完整性'
            Emit-Step 'check-files' '检查插件文件完整性'
            if (-not $state.plugin.installed) {
                Complete-Step 'check-files' 'fail' '尚未安装插件，请先返回首页执行安装'
                Write-Log 'END|fail'
                exit 1
            }
            if ($state.plugin.current) { Complete-Step 'check-files' 'ok' '插件文件完整且为最新版本' }
            else { Complete-Step 'check-files' 'warn' '已安装的插件文件与当前源不一致' }
            Write-Log "END|$script:Worst"
            exit 0
        }
        $plan = @('check-files=检查插件文件完整性')
        if ($state.captae.cliPath) { $plan += 'verify-captae=验证 Captae 能识别目标页面' }
        if ($ytdlpList.Count -gt 0) { $plan += 'verify-ytdlp=验证 yt-dlp 已加载插件' }
        Write-Log ('PLAN|' + ($plan -join '|'))
        Emit-Step 'check-files' '检查插件文件完整性'
        if (-not $state.plugin.installed) {
            Complete-Step 'check-files' 'fail' '尚未安装插件，请先返回首页执行安装'
            Write-Log 'END|fail'
            exit 1
        }
        if (-not $state.plugin.current) {
            Complete-Step 'check-files' 'warn' '检测到已安装的插件不是最新版本，建议返回首页一键更新'
        } else {
            Complete-Step 'check-files' 'ok' '插件文件完整且为最新版本'
        }
        if ($state.captae.cliPath) { Step-VerifyCaptae $state.captae.cliPath }
        if ($ytdlpList.Count -gt 0) { Step-VerifyYtDlp $ytdlpList }
        Write-Log "END|$script:Worst"
        if ($script:Worst -eq 'fail') { exit 1 }
        exit 0
    }

    $plan = @()
    if ($Action -eq 'install-captae') { $plan += 'captae-install=下载并安装 Captae 桌面版' }
    $plan += 'files=写入插件文件'
    if (-not $skipVerify) {
        if ($Action -eq 'install-captae' -or $state.captae.cliPath) { $plan += 'verify-captae=验证 Captae 能识别目标页面' }
        if ($ytdlpList.Count -gt 0) { $plan += 'verify-ytdlp=验证 yt-dlp 已加载插件' }
    }
    Write-Log ('PLAN|' + ($plan -join '|'))

    if ($Action -eq 'install-captae') {
        $r = Step-InstallCaptae
        if (-not $r.proceed) { Write-Log 'END|fail'; exit 1 }
    }
    if (-not (Step-WritePlugin)) { Write-Log 'END|fail'; exit 1 }

    if ($skipVerify) {
        Write-Log 'LOG|已按离线模式跳过在线联网验证（插件文件哈希已核对）'
        Write-Log "END|$script:Worst"
        exit 0
    }

    # 安装完成后重新读取环境状态，确保使用新装好的桌面 GUI / CLI / yt-dlp 路径验证
    $fresh = Get-EnvState
    $cli = $fresh.captae.cliPath
    if ($Action -eq 'install-captae' -or $state.captae.cliPath) {
        Step-VerifyCaptae $cli
    }
    $freshYtdlp = @($fresh.ytdlp.paths)
    if ($freshYtdlp.Count -gt 0) {
        Step-VerifyYtDlp $freshYtdlp
    } elseif ($ytdlpList.Count -gt 0) {
        Step-VerifyYtDlp $ytdlpList
    }
    if (-not $fresh.captae.installed -and -not $fresh.ytdlp.installed) {
        Write-Log 'LOG|插件已预装到标准目录，之后安装 Captae 或 yt-dlp 也会自动生效'
    }
    Write-Log "END|$script:Worst"
    if ($script:Worst -eq 'fail') { exit 1 }
    exit 0
}

if ($MyInvocation.InvocationName -ne '.') { Invoke-Main }
