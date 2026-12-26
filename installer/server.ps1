# mrds66 安装器本地后端（Windows）
# 设计：仅监听 127.0.0.1 随机端口 + 一次性 token + Host 校验；
#       前端静态文件来自 ui\，耗时业务全部在 core.ps1 子进程中运行，日志文件做事件通道。
param([switch]$NoBrowser, [int]$Port = 0)

$ErrorActionPreference = 'Stop'
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$UiDir = Join-Path $Here 'ui'
$Core = Join-Path $Here 'core.ps1'
. $Core   # 只加载函数（Get-EnvState / Find-CaptaeGui / Start-CaptaeDesktop 等），不执行 main

$Mime = @{
    '.html' = 'text/html; charset=utf-8'; '.css' = 'text/css; charset=utf-8'
    '.js'   = 'text/javascript; charset=utf-8'; '.svg' = 'image/svg+xml'; '.png' = 'image/png'
    '.ico'  = 'image/x-icon'; '.json' = 'application/json; charset=utf-8'
}

function Hide-OwnConsole {
    try {
        Add-Type -Namespace Win -Name Native -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow();
[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
'@
        $h = [Win.Native]::GetConsoleWindow()
        if ($h -ne [IntPtr]::Zero) { [void][Win.Native]::ShowWindow($h, 6) }  # 6 = 最小化
    }
    catch { }
}

function Find-Browser {
    $roots = @($env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:LOCALAPPDATA) | Where-Object { $_ }
    foreach ($rel in 'Microsoft\Edge\Application\msedge.exe', 'Google\Chrome\Application\chrome.exe') {
        foreach ($r in $roots) {
            $p = Join-Path $r $rel
            if (Test-Path -LiteralPath $p) { return $p }
        }
    }
    return $null
}

function Send-Bytes($ctx, [int]$Status, [string]$Type, [byte[]]$Bytes) {
    $res = $ctx.Response
    $res.StatusCode = $Status
    $res.ContentType = $Type
    $res.Headers['Cache-Control'] = 'no-store'
    $res.Headers['X-Content-Type-Options'] = 'nosniff'
    $res.ContentLength64 = $Bytes.Length
    $res.OutputStream.Write($Bytes, 0, $Bytes.Length)
    $res.OutputStream.Close()
}

function Send-Json($ctx, [int]$Status, $Obj) {
    $json = ConvertTo-Json -InputObject $Obj -Depth 6 -Compress
    Send-Bytes $ctx $Status 'application/json; charset=utf-8' ([Text.Encoding]::UTF8.GetBytes($json))
}

function Read-JsonBody($req) {
    if ($req.ContentLength64 -gt 65536) { throw '请求体过大' }
    $reader = New-Object IO.StreamReader($req.InputStream, [Text.Encoding]::UTF8)
    $raw = $reader.ReadToEnd()
    if (-not $raw -or -not $raw.Trim()) { return @{} }
    return ($raw | ConvertFrom-Json)
}

function Test-ValidProbeUrl([string]$Url) {
    if ([string]::IsNullOrWhiteSpace($Url) -or $Url.Length -gt 2048) { return $false }
    foreach ($ch in $Url.ToCharArray()) {
        if ([int]$ch -le 32 -or [int]$ch -eq 127) { return $false }
    }
    $uri = $null
    if (-not [Uri]::TryCreate($Url, [UriKind]::Absolute, [ref]$uri)) { return $false }
    return (($uri.Scheme -eq 'http' -or $uri.Scheme -eq 'https') -and [bool]$uri.Host)
}

function Read-JobLines([string]$Path, [int]$Since) {
    $lines = @()
    if (Test-Path -LiteralPath $Path) {
        $fs = [IO.File]::Open($Path, 'Open', 'Read', 'ReadWrite')
        try {
            $text = (New-Object IO.StreamReader($fs, [Text.Encoding]::UTF8)).ReadToEnd()
        }
        finally { $fs.Dispose() }
        $all = @($text -split "`r?`n" | Where-Object { $_ -ne '' })
        # 只返回完整行：最后一行若没有换行结尾则可能写了一半
        if ($text.Length -gt 0 -and -not ($text.EndsWith("`n"))) { $all = @($all | Select-Object -SkipLast 1) }
        if ($all.Count -gt $Since) { $lines = @($all[$Since..($all.Count - 1)]) }
        return @{ lines = $lines; count = $all.Count }
    }
    return @{ lines = @(); count = 0 }
}

$job = $null
try {
    if (-not $NoBrowser) { Hide-OwnConsole }

    # 找空闲端口并监听
    $listener = $null
    for ($i = 0; $i -lt 20 -and -not $listener; $i++) {
        $tryPort = if ($Port -gt 0) { $Port } else { Get-Random -Minimum 20000 -Maximum 60000 }
        $l = New-Object Net.HttpListener
        $l.Prefixes.Add("http://127.0.0.1:$tryPort/")
        try { $l.Start(); $listener = $l; $Port = $tryPort } catch { $l.Close() }
    }
    if (-not $listener) { throw '找不到可用的本地端口' }

    $token = [guid]::NewGuid().ToString('N')
    $hostHeader = "127.0.0.1:$Port"
    $url = "http://$hostHeader/"
    $closingSince = $null
    $lastRequest = Get-Date
    $running = $true

    if (-not $NoBrowser) {
        $browser = Find-Browser
        if ($browser) { Start-Process -FilePath $browser -ArgumentList "--app=$url", '--window-size=920,760' }
        else { Start-Process $url }
    }
    Write-Host "mrds66 installer: $url"

    $ctxTask = $null
    while ($running) {
        # 页面关闭后 4 秒内没人再请求且没有任务在跑 → 自动退出
        if ($closingSince -and ((Get-Date) - $closingSince).TotalSeconds -gt 4 -and (-not $job -or $job.proc.HasExited)) { break }
        if (((Get-Date) - $lastRequest).TotalMinutes -gt 30 -and (-not $job -or $job.proc.HasExited)) { break }

        if ($null -eq $ctxTask) { $ctxTask = $listener.GetContextAsync() }
        if (-not $ctxTask.Wait(300)) { continue }
        $ctx = $ctxTask.Result
        $ctxTask = $null
        $lastRequest = Get-Date
        $closingSince = $null
        try {
            $req = $ctx.Request
            $path = $req.Url.AbsolutePath
            if ($req.Headers['Host'] -ne $hostHeader) { Send-Json $ctx 403 @{ ok = $false; error = 'bad host' }; continue }

            if ($path.StartsWith('/api/')) {
                $t = $req.Headers['X-Token']; if (-not $t) { $t = $req.QueryString['t'] }
                if ($t -ne $token) { Send-Json $ctx 403 @{ ok = $false; error = 'bad token' }; continue }

                switch ($path) {
                    '/api/status' { Send-Json $ctx 200 @{ ok = $true; state = (Get-EnvState) } }
                    '/api/run' {
                        if ($req.HttpMethod -ne 'POST') { Send-Json $ctx 405 @{ ok = $false }; continue }
                        $body = Read-JsonBody $req
                        $reqAction = [string]$body.action
                        if ($reqAction -notin 'install-plugin', 'install-captae', 'verify', 'uninstall') {
                            Send-Json $ctx 400 @{ ok = $false; error = 'bad action' }; continue
                        }
                        $customProbe = ''
                        if ($body.PSObject.Properties['probeUrl'] -and $body.probeUrl) {
                            $customProbe = ([string]$body.probeUrl).Trim()
                            if (-not (Test-ValidProbeUrl $customProbe)) {
                                Send-Json $ctx 400 @{ ok = $false; error = '测试链接格式不正确（仅支持合法的 http/https 链接）' }; continue
                            }
                        }
                        if ($job -and -not $job.proc.HasExited) {
                            Send-Json $ctx 409 @{ ok = $false; error = '已有任务在运行' }; continue
                        }
                        if ($job -and $job.log -and (Test-Path -LiteralPath $job.log)) {
                            Remove-Item -LiteralPath $job.log -Force -ErrorAction SilentlyContinue
                        }
                        $id = [guid]::NewGuid().ToString('N').Substring(0, 8)
                        $log = Join-Path ([IO.Path]::GetTempPath()) "mrds66-job-$id.log"
                        $args2 = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$Core`"", '-Action', $reqAction, '-LogFile', "`"$log`"")
                        if ($env:MRDS66_SKIP_ONLINE_VERIFY -eq '1') { $args2 += '-SkipOnlineVerify' }
                        $oldProbeEnv = $env:MRDS66_PROBE_URL
                        try {
                            if ($customProbe) { $env:MRDS66_PROBE_URL = $customProbe }
                            elseif ($oldProbeEnv) { $env:MRDS66_PROBE_URL = $oldProbeEnv }
                            $proc = Start-Process -FilePath 'powershell.exe' -ArgumentList $args2 -WindowStyle Hidden -PassThru
                        } finally {
                            if ($null -ne $oldProbeEnv) { $env:MRDS66_PROBE_URL = $oldProbeEnv }
                            else { Remove-Item Env:MRDS66_PROBE_URL -ErrorAction SilentlyContinue }
                        }
                        $job = @{ id = $id; proc = $proc; log = $log }
                        Send-Json $ctx 200 @{ ok = $true; id = $id }
                    }
                    '/api/job' {
                        if (-not $job -or $req.QueryString['id'] -ne $job.id) {
                            Send-Json $ctx 404 @{ ok = $false; error = 'no such job' }; continue
                        }
                        $since = 0; [void][int]::TryParse($req.QueryString['since'], [ref]$since)
                        $exited = $job.proc.HasExited          # 先判断退出，再读日志，避免丢最后几行
                        $r = Read-JobLines $job.log $since
                        Send-Json $ctx 200 @{
                            ok       = $true
                            lines    = [string[]]@($r.lines)
                            next     = [int]$r.count
                            done     = [bool]$exited
                            exitCode = $(if ($exited) { $job.proc.ExitCode } else { $null })
                        }
                    }
                    '/api/launch-captae' {
                        if ($req.HttpMethod -ne 'POST') { Send-Json $ctx 405 @{ ok = $false }; continue }
                        $body = Read-JsonBody $req
                        $isRestart = [bool]($body.PSObject.Properties['restart'] -and $body.restart)
                        $launch = Start-CaptaeDesktop -Restart $isRestart
                        Send-Json $ctx 200 @{ ok = [bool]$launch.ok; error = [string]$launch.error }
                    }
                    '/api/open-dir' {
                        if ($req.HttpMethod -ne 'POST') { Send-Json $ctx 405 @{ ok = $false }; continue }
                        $openTarget = if (Test-Path -LiteralPath $PackageDir) { $PackageDir }
                            elseif (Test-Path -LiteralPath $PluginsRoot) { $PluginsRoot }
                            else { $null }
                        if (-not $openTarget) { Send-Json $ctx 404 @{ ok = $false; error = '插件目录尚未创建' }; continue }
                        Start-Process -FilePath 'explorer.exe' -ArgumentList "`"$openTarget`"" | Out-Null
                        Send-Json $ctx 200 @{ ok = $true; path = $openTarget }
                    }
                    '/api/bye' { $closingSince = Get-Date; Send-Json $ctx 200 @{ ok = $true } }
                    '/api/quit' { Send-Json $ctx 200 @{ ok = $true }; $running = $false }
                    default { Send-Json $ctx 404 @{ ok = $false } }
                }
                continue
            }

            # 静态文件
            $rel = if ($path -eq '/') { 'index.html' } else { [Uri]::UnescapeDataString($path.TrimStart('/')) }
            $full = [IO.Path]::GetFullPath((Join-Path $UiDir $rel))
            $uiFull = [IO.Path]::GetFullPath($UiDir) + [IO.Path]::DirectorySeparatorChar
            if (-not $full.StartsWith($uiFull, [StringComparison]::OrdinalIgnoreCase) -or -not (Test-Path -LiteralPath $full -PathType Leaf)) {
                Send-Bytes $ctx 404 'text/plain; charset=utf-8' ([Text.Encoding]::UTF8.GetBytes('Not found')); continue
            }
            $ext = [IO.Path]::GetExtension($full).ToLowerInvariant()
            $type = if ($Mime.ContainsKey($ext)) { $Mime[$ext] } else { 'application/octet-stream' }
            if ($ext -eq '.html') {
                $text = [IO.File]::ReadAllText($full, [Text.Encoding]::UTF8).Replace('{{TOKEN}}', $token)
                Send-Bytes $ctx 200 $type ([Text.Encoding]::UTF8.GetBytes($text))
            }
            else { Send-Bytes $ctx 200 $type ([IO.File]::ReadAllBytes($full)) }
        }
        catch {
            try { Send-Json $ctx 500 @{ ok = $false; error = $_.Exception.Message } } catch { }
        }
    }
    $listener.Stop()
    exit 0
}
catch {
    Write-Host "启动失败：$($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
finally {
    if ($job -and $job.log -and (-not $job.proc -or $job.proc.HasExited) -and (Test-Path -LiteralPath $job.log)) {
        Remove-Item -LiteralPath $job.log -Force -ErrorAction SilentlyContinue
    }
}
