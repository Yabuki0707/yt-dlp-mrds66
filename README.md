# yt-dlp-mrds66

给 [yt-dlp](https://github.com/yt-dlp/yt-dlp) 用的每日大赛 extractor 插件，Captae 的自带下载引擎直接可用。装上之后，把文章页链接丢给 yt-dlp 或 Captae，它会自己从页面里取出 m3u8 并下载成 mp4。站点换随机域名也不用改。

## 它解决什么

页面本身不暴露 mp4，播放器配置藏在 `div.dplayer` 的 `data-config` 属性里，里面是 h264 和 h265 两路 HLS 地址，带有时效签名。yt-dlp 自带的 generic extractor 不认识这个页面结构，会报 `Unsupported URL`。插件做三件事：

1. 回源抓页面（绕开 CDN 缓存里过期的签名）；
2. 从 `data-config` 和 JSON-LD 里取出标题、时长、封面、标签和两路 m3u8；
3. 交给 yt-dlp 原生的 HLS 下载器处理 AES-128 解密、分片合并和 remux。

## 安装

两种宿主，各有一个一键脚本。插件本体相同，区别只在检测和验证的对象。

### 给 Captae

一行命令，不用 clone：

```powershell
irm https://raw.githubusercontent.com/Yabuki0707/yt-dlp-mrds66/main/scripts/install-captae.ps1 | iex
```

macOS / Linux：

```bash
curl -fsSL https://raw.githubusercontent.com/Yabuki0707/yt-dlp-mrds66/main/scripts/install-captae.sh | bash
```

从 checkout 运行也可以：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install-captae.ps1
```

```bash
bash ./scripts/install-captae.sh
```

脚本会自动找到 Captae 自带的下载引擎，把插件装进它的插件目录，然后用 `captae probe` 验证。装完重启 Captae，粘贴文章链接即可。

### 给独立 yt-dlp

```powershell
irm https://raw.githubusercontent.com/Yabuki0707/yt-dlp-mrds66/main/scripts/install-ytdlp.ps1 | iex
```

macOS / Linux：

```bash
curl -fsSL https://raw.githubusercontent.com/Yabuki0707/yt-dlp-mrds66/main/scripts/install-ytdlp.sh | bash
```

也可以用 pip：

```bash
pip install git+https://github.com/Yabuki0707/yt-dlp-mrds66
```

### 手动安装

把本仓库的 `yt_dlp_plugins` 目录放进一个插件包文件夹，再整个复制到插件目录：

| 平台 | 路径 |
|---|---|
| Windows | `%APPDATA%\yt-dlp\plugins\yt-dlp-mrds66\yt_dlp_plugins` |
| macOS | `~/Library/Application Support/yt-dlp/plugins/yt-dlp-mrds66/yt_dlp_plugins` |
| Linux | `${XDG_CONFIG_HOME:-~/.config}/yt-dlp/plugins/yt-dlp-mrds66/yt_dlp_plugins` |

也可以放在 yt-dlp 可执行文件旁边的 `yt-dlp-plugins\yt-dlp-mrds66\yt_dlp_plugins`。

Captae 自带的引擎在 `%LOCALAPPDATA%\Captae\yt-dlp\yt-dlp.exe`，上面 Windows 的路径对它同样生效。

pip 安装和手动安装不要同时存在：yt-dlp 会优先加载用户插件目录里的副本，旧版本会盖住新版本。

### 验证

Captae：

```bash
captae probe "<页面链接>" --json
# {"ok":true,"site":"Mrds66","title":"...","duration":759}
```

yt-dlp：

```bash
yt-dlp --verbose --simulate "<页面链接>"
# [debug] Extractor Plugins: Mrds66IE
```

## 用法

```bash
yt-dlp "https://www.mrds66.com/archives/200543/"
```

在 Captae 里直接粘贴文章页链接即可，`download` 工具会走同一条链路。

常用参数：

```bash
# 只列格式，不下载
yt-dlp -F "<页面链接>"

# 选 h264（兼容性最好，默认优先）
yt-dlp -f "h264" "<页面链接>"

# 选 h265（体积更小，需要播放器支持 HEVC）
yt-dlp -f "h265" "<页面链接>"

# 关闭回源参数（调试用）
yt-dlp --extractor-args "mrds66:norefresh" "<页面链接>"
```

## 和报告里的四道防护对应

| 防护 | 插件里的处理 |
|---|---|
| CDN 缓存导致 `auth_key` 过期 | 默认给页面 URL 追加纳秒级 `t` 参数强制回源；m3u8 失效时自动重抓一次页面 |
| CloudFront 的 TLS 指纹拦截 | 页面请求自动使用 `chrome` impersonation（yt-dlp 内置 curl_cffi 时生效） |
| DNS 污染 | 插件不碰 DNS。用系统代理、DoH 或 hosts 指向真实 CloudFront IP 即可 |
| 数据中心 IP 被封 | 换出口 IP 或走代理，不属于插件职责 |

DNS 污染的手动处理示例（Windows，管理员权限）：

```powershell
# 先查真实 IP
curl.exe "https://dns.google/resolve?name=www.mrds66.com&type=A"

# 写入 hosts
Add-Content "$env:SystemRoot\System32\drivers\etc\hosts" "18.64.67.50 www.mrds66.com"
```

## 限制

- 只匹配 6 位文章 ID 的 `/archives/<id>` 与 `/video/<id>` 路径，抓页面后用页面特征确认是不是每日大赛；不是就交给原本处理该站的提取器。站点换随机域名不需要改插件。
- h265 流默认排在 h264 之后，避免播放器不兼容。
- 页面结构是私有主题（Mirages）生成的，改版后 `data-config` 可能变形；解析失败会给出明确报错。

## 本地页面

- `site/index.html`：Captae 版介绍和一键注入命令。
- `site/ytdlp.html`：独立 yt-dlp 版介绍、pip 安装和命令用法。

直接双击打开，或者起一个本地静态服务：

```bash
python -m http.server -d site 8000
```

## 测试

```bash
pip install -e ".[test]"
pytest
```

集成测试需要联网，默认不跑：

```bash
pytest -m integration
```

## License

MIT
