<div align="center">

# yt-dlp-mrds66

**「yt-dlp 原生扩展 + Captae 桌面插件」双生态每日大赛（mrds66）解析方案**  
一次安装，独立 **yt-dlp** 与 **[Captae](https://github.com/sol1560/Captae)** 共用插件目录，双端同步解析与下载。

<p>
  <a href="https://github.com/Yabuki0707/yt-dlp-mrds66/releases/latest">
    <img src="https://img.shields.io/github/v/release/Yabuki0707/yt-dlp-mrds66?style=flat-square&label=Release&color=0f766e" alt="GitHub Release">
  </a>
  <a href="https://github.com/Yabuki0707/yt-dlp-mrds66/actions/workflows/test.yml">
    <img src="https://github.com/Yabuki0707/yt-dlp-mrds66/actions/workflows/test.yml/badge.svg" alt="CI Tests">
  </a>
  <a href="https://github.com/Yabuki0707/yt-dlp-mrds66/releases">
    <img src="https://img.shields.io/github/downloads/Yabuki0707/yt-dlp-mrds66/total?style=flat-square&label=Downloads&color=0d9488" alt="Total Downloads">
  </a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/OS-Windows%20%7C%20macOS%20%7C%20Linux-475569?style=flat-square" alt="Supported OS">
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/License-MIT-16a34a?style=flat-square" alt="MIT License">
  </a>
</p>

<p>
  <a href="https://github.com/Yabuki0707/yt-dlp-mrds66/archive/refs/heads/main.zip">
    <img src="https://img.shields.io/badge/%E2%AC%87_%E4%B8%8B%E8%BD%BD_main_%E6%BA%90%E7%A0%81%E5%8C%85-0f766e?style=for-the-badge" alt="下载 main 源码包">
  </a>
  <a href="https://github.com/Yabuki0707/yt-dlp-mrds66/releases/latest">
    <img src="https://img.shields.io/badge/Releases_%E8%8E%B7%E5%8F%96%E5%8F%91%E8%A1%8C%E5%8C%85-1e293b?style=for-the-badge&logo=github" alt="前往 Releases">
  </a>
  <a href="https://github.com/sol1560/Captae/releases/latest">
    <img src="https://img.shields.io/badge/Captae_%E5%AE%98%E6%96%B9%E9%A1%B5%E9%9D%A2-334155?style=for-the-badge" alt="Captae 桌面端">
  </a>
</p>

[快速上手](#-快速上手) · [下载与版本说明](#-下载与版本说明) · [网络与 PoW 反爬](#-网络代理与-pow-反爬说明) · [命令行速查](#-验证与命令行速查) · [安装器原理与安全设计](#-底层原理与安全设计) · [常见问题](#-常见问题)

</div>

---

> [!IMPORTANT]
> **关于 `v1.0.0` 旧一键安装包**：`v1.0.0` 便携包里的安装器存在旧版问题（GUI 与 CLI 进程判断混淆、部分平台 Captae 选包与安装路径错误、验证逻辑误报等），请勿再下载使用 `v1.0.0`。请直接下载 **[v1.0.1 便携安装包（portable.zip）](https://github.com/Yabuki0707/yt-dlp-mrds66/releases/download/v1.0.1/yt-dlp-mrds66-v1.0.1-portable.zip)**，或前往 **[Releases 页](https://github.com/Yabuki0707/yt-dlp-mrds66/releases/latest)** 获取后续版本。

## 🚀 快速上手

### 方式 A：图形安装器（推荐）

1. 下载 **[`yt-dlp-mrds66-v1.0.1-portable.zip`](https://github.com/Yabuki0707/yt-dlp-mrds66/releases/download/v1.0.1/yt-dlp-mrds66-v1.0.1-portable.zip)**（最新版本也可在 [Releases 页](https://github.com/Yabuki0707/yt-dlp-mrds66/releases/latest) 获取），完整解压。
2. 启动安装器：
   - **Windows**：双击根目录 **`一键安装.bat`**（使用系统自带 Windows PowerShell 5.1，无需装 Python）。
   - **macOS / Linux**：在解压目录终端运行 `bash installer/install.sh`（使用系统 `python3`，仅依赖 Python 标准库，建议 Python 3.11+）。
3. 安装器会自动体检 Captae 与 yt-dlp 并写入**用户级共用插件目录**：
   - 未装 Captae 可让安装器从 Captae 官方 Release 下载安装包，**核对官方 `SHA256SUMS.txt`** 后按系统规则安装（详见下文跨平台说明）。
   - 在「指定链接测试（可选）」输入框里可填入任意当前可用的 mrds66 文章链接（`/archives/数字/` 或 `/video/数字/`），再点「测试链接」复检——默认测试帖失效或域名轮换时不用干等。
4. 让 Captae 生效：点击安装器内的「重启 Captae」按钮（该按钮**只重启桌面 GUI**，不会动后台 `captae` CLI 的 MCP / native-host 进程），或手动从系统托盘退出并重开 Captae。

```mermaid
flowchart LR
    A["一键安装.bat / bash installer/install.sh"] --> B{"自动体检本机环境"}
    B --> C["写入共用插件目录<br/>yt-dlp/plugins/yt-dlp-mrds66"]
    B --> D{"未装 Captae 时可选自动安装"}
    D --> C
    C --> E["Captae 桌面 GUI<br/>重启 GUI 后识别 Mrds66"]
    C --> F["独立 yt-dlp CLI<br/>自动加载 Mrds66IE"]
```

### 方式 B：纯手动插件部署

把 `plugin.zip` 里的 **`yt_dlp_plugins/` 文件夹整体**解压到对应目录（最终路径形如 `.../yt-dlp-mrds66/yt_dlp_plugins/extractor/mrds66.py`）：

| 平台 | 用户级共用插件目录 |
|---|---|
| Windows | `%APPDATA%\yt-dlp\plugins\yt-dlp-mrds66` |
| macOS | `~/Library/Application Support/yt-dlp/plugins/yt-dlp-mrds66` |
| Linux | `${XDG_CONFIG_HOME:-~/.config}/yt-dlp/plugins/yt-dlp-mrds66` |

> 注意层级：`.../plugins` 是 yt-dlp 扫描的容器目录，插件包文件夹 `yt-dlp-mrds66` 必须在它下一层，里面再装 `yt_dlp_plugins`。把 `yt_dlp_plugins` 直接塞进 `--plugin-dirs` 或拍平目录层级都会导致插件加载不到。

---

## 📦 下载与版本说明

每个 Release（含 `v1.0.1+`）由 GitHub Actions 在离线测试通过后自动构建并附带 `SHA256SUMS.txt`：

| 发行物 | 适用场景 | 安装方式 |
|---|---|---|
| `yt-dlp-mrds66-v<版本>-portable.zip` | 使用图形安装器的用户 | 解压后双击 `一键安装.bat`（macOS / Linux 运行 `bash installer/install.sh`） |
| `yt-dlp-mrds66-v<版本>-plugin.zip` | 手动部署插件的高级用户 | 把压缩包内 `yt_dlp_plugins/` 放进上表的 `.../plugins/yt-dlp-mrds66/` |
| `yt_dlp_mrds66-<版本>-py3-none-any.whl` / `.tar.gz` | `pip` 包环境用户 | `pip install <下载的文件>`（要求 Python ≥ 3.11） |

- 打 tag（如 `v1.0.1`）会触发 `.github/workflows/release.yml` 自动跑离线测试、校验 tag 与 `pyproject.toml` 版本一致、构建上述全部发行物并发布 Release。也可手动触发 `workflow_dispatch` 只生成 Actions 构建产物而不发 Release。
- 本地手动复现打包：`python -m pip install build && python scripts/build_release.py`。

---

## 🌐 网络、代理与 PoW 反爬说明

站点域名轮换频繁，且全站前置了 **JS SHA-256 PoW 反爬验证**：未通过验证时 CloudFront 会返回 HTTP 403 的 `Loading` 页面，页面内嵌一段种子字符串，要求浏览器计算 `sha256(种子 + ":" + n)` 使其十六进制前 3 位为 `000`（前 12 位为 0），再写入 Cookie `mdv=<n>` 后刷新页面。因此旧版插件常把 403 当成“站点挂了”。

本插件内置了对应的自动处理：

1. **本地自动求解 PoW**：识别到 PoW 挑战页时，在本地计算合法 `n`（毫秒级），携带 `Cookie: mdv=<n>` 自动重试原请求，并在当前提取器实例内缓存该 Cookie 供后续请求复用。
2. **保守重试上限**：单次页面请求最多自动重试 2 次 PoW；若仍被拦截或出现频率限制（页面 JS 自身也有 30 秒尝试频率限制），会抛出**明确的 PoW / HTTP 状态错误**，而不是静默重定向给 Generic 造成双倍请求或误报。
3. **代理使用**：如果你的网络环境直连被 CloudFront 频繁挑战或限速，可给 yt-dlp 指定代理（已通过代理实测验证完整链路）：
   ```bash
   yt-dlp --proxy "http://127.0.0.1:7897" -F "https://<当前可用域名>/archives/200543/"
   ```
   安装器及 `core.ps1` / `server.py` 的在线验证也会继承进程环境中的 `HTTP_PROXY` / `HTTPS_PROXY` 设置。Captae 桌面端是否走代理取决于 Captae 自身的代理设置或系统代理。
4. **非 ASCII 路径兼容**：在含中文等非 ASCII 字符的虚拟环境路径下，`curl_cffi` 偶尔会因无法读取 `certifi/cacert.pem` 而报 `curl: (77) ... CAfile`。插件在页面下载和 m3u8 拉流两处都实现了识别到该错误后**自动回退默认 TLS 请求**（回退后的请求同样享受 PoW 自动解题）。若显式要求强制 TLS 指纹（见 `requireimpersonate`），则不自动回退。

---

## 🛠 验证与命令行速查

```bash
# 1. 验证 Captae 已识别站点（"site" 字段为 yt-dlp 的 extractor_key，即 "Mrds66"）
captae probe "https://<domain>/archives/123456/" --json

# 2. 验证 yt-dlp 已加载插件（日志包含 Extractor Plugins: Mrds66IE）
yt-dlp --verbose --simulate "https://<domain>/archives/123456/"

# 3. 列出可用流格式（format ID 已规范化为干净的 h264 / h265；存在多条变体时为 h264-1 等）
yt-dlp -F "https://<domain>/archives/123456/"

# 4. 精确指定编码下载（默认仍优先 H.264，兼容性更好；H.265 体积更小）
yt-dlp -f "h264" "https://<domain>/archives/123456/"
yt-dlp -f "h265" "https://<domain>/archives/123456/"

# 5. 代理示例
yt-dlp --proxy "http://127.0.0.1:7897" -f "h264" "https://<domain>/archives/123456/"

# 6. 提取器参数：关闭页面回源防缓存参数 t
yt-dlp --extractor-args "mrds66:norefresh" "https://<domain>/archives/123456/"

# 7. 强制要求浏览器 TLS impersonation（不可用则直接报错，不回退）
yt-dlp --extractor-args "mrds66:requireimpersonate" "https://<domain>/archives/123456/"
```

<details>
<summary>📂 <b>无界面命令行安装器、pip 安装与测试</b></summary>

#### 1. Windows PowerShell 命令行调用

```powershell
powershell -ExecutionPolicy Bypass -File .\installer\core.ps1 -Action status          # 输出环境检测 JSON（含 cliPath / guiPath / running）
powershell -ExecutionPolicy Bypass -File .\installer\core.ps1 -Action install-plugin  # 安装/更新插件并验证
powershell -ExecutionPolicy Bypass -File .\installer\core.ps1 -Action install-captae  # 下载校验并安装 Captae + 插件
powershell -ExecutionPolicy Bypass -File .\installer\core.ps1 -Action verify          # 仅做体检
powershell -ExecutionPolicy Bypass -File .\installer\core.ps1 -Action uninstall       # 卸载插件（只删 yt-dlp-mrds66 目录）

# 可选参数 / 环境变量：
#   -ProbeUrl "https://..."  指定自定义测试链接（也可用 MRDS66_PROBE_URL / MRDS66_PROBE_URLS 环境变量）
#   -SkipOnlineVerify        （或 MRDS66_SKIP_ONLINE_VERIFY=1）只做文件哈希校验、跳过联网验证
```

卸载时仅删除用户插件根目录下的 `yt-dlp-mrds66` 子目录，不影响 Captae 与 yt-dlp 本体，也不影响同级的其他 yt-dlp 插件。

#### 2. pip 本地安装与测试

```bash
# 注意：pip 安装与用户插件目录副本并存时，yt-dlp 优先加载用户插件目录副本；建议二选一
pip install .

# 离线测试（CI 与本地默认测试均不访问真实目标站）
pip install -e ".[test]"
pytest

# 可选联网集成测试（设置 MRDS66_INTEGRATION=1 才运行；需自行确保网络可访问站点）
MRDS66_INTEGRATION=1 pytest -m integration
```

</details>

---

## 🧩 底层原理与安全设计

| 环节 | 实现与边界说明 |
|---|---|
| **域名轮换识别与无误伤** | 窄匹配 `http(s)://<host>/(archives\|video)/<6位数字>`，拉取页面后二次校验 `dplayer` + `data-config` + `data-video_id`/`data-media_id` 指纹。只有**页面成功下载且确认不是目标页**时才移交其他内置提取器或 Generic；页面下载失败直接抛出原始错误，不再二次请求。 |
| **站点 PoW 反爬** | 识别 `mdv=` + `sha256` + `reload(` 特征挑战页并本地求解 12-bit SHA-256 PoW，写入 `mdv` Cookie 重试并实例级缓存；拒绝把含播放器配置的页面误判为 PoW 页。 |
| **CDN 缓存与 `auth_key` 过期** | `_cache_bust()` 在保留原 query 与 fragment 的前提下替换/追加 `t` 参数强制回源（`norefresh` 可关）。页面拉流首次不完整时会清上一轮错误并重新抓页重试一次。 |
| **编码选择（`h264` / `h265`）** | `_extract_m3u8_formats` 默认会在 `m3u8_id` 后追加码率后缀生成 `h264-1000` 之类的 ID；本插件重写成干净的 `h264` / `h265`（多变体依次加序号并去重），同时保留 H.264 `preference=0`、H.265 `preference=-1`，因此 `-f h264` / `-f h265` 精确命中，默认仍优先 H.264。 |
| **m3u8 与 Referer / TLS 指纹** | 提取清单时携带页面 `Referer` 与可用的 `ImpersonateTarget`（透传给下载器），`--impersonate` 参数可覆盖默认 `chrome`；遇到本地 `curl_cffi` 证书路径错误时按上文规则自动回退。 |
| **多视频与元数据** | 扫描全部 `div.dplayer`：单视频返回单条目，多视频输出 `multi_video` 播放列表；结合 JSON-LD `VideoObject` 与 OpenGraph 提取标题、封面、时长、发布时间与标签。 |
| **SSRF / DoS 解析边界（如实边界）** | 纯标准库 `_mrds_parser.py` 限制输入规模（HTML ≤ 8MB、JSON-LD ≤ 64 块且总量 ≤ 4MB、BFS 队列节点上限 10 万、`description` ≤ 2000 字符、`tags` ≤ 32 条×80 字符）；媒体/封面仅接受公网 HTTP/HTTPS URL，拒绝私网/回环/非全局 IP、`localhost`/`.local`、IPv4 非标准写法（纯整数、短格式 `127.1`、十六进制、八进制）、IPv4-mapped IPv6 私网地址、IPv6 zone id 与尾点变体，重复 `video_id` 自动去冲突。**注意：这是字面主机/IP 层过滤，不替代下载器层面的 DNS 解析与重定向目标校验。** |
| **安装器权限与进程边界** | 后端仅绑定 `127.0.0.1` 随机端口，校验 `Host` 与一次性随机 `X-Token`；POST JSON 限制 64KB，自定义测试链接经协议与长度校验；下载 Captae 强制核对 `SHA256SUMS.txt`（精确按文件名匹配，`*` 前缀兼容）与安装包大小上限，采用临时文件原子替换。GUI 识别与重启只针对 `captae-desktop`（不含 `captae` CLI sidecar），关闭窗口或调 `/api/quit` 后服务自动退出。 |

### 安装 Captae 的跨平台真实行为

| 平台 | 自动选包与安装行为 | 失败兜底 |
|---|---|---|
| **Windows** | 选择官方 Windows `.exe` 安装包，校验 SHA-256 后运行官方安装向导（可能弹 SmartScreen，点「更多信息 → 仍要运行」） | 保留安装包或给出明确错误，不谎报成功 |
| **macOS** | 严格区分 Apple Silicon（`arm64` / `aarch64` `.dmg`）与 Intel（`x86_64` `.dmg` / 通用包），只下匹配架构的 dmg；挂载只读 dmg → 复制 `Captae.app` 到 `/Applications`（不可写则 `~/Applications`）→ 卸载挂载。若官方 Release 只有 arm64 dmg，Intel Mac 会明确报错而不是装错架构 | 若复制失败会把 dmg 放到 `~/Downloads` 并提示手动拖入「应用程序」 |
| **Linux** | 优先匹配 CPU 架构的 `AppImage`（`x86_64` 或 `arm64`），装入 `~/.local/share/captae/Captae.AppImage` 并赋予执行权限、写入 `~/.local/share/applications/captae.desktop` 应用菜单入口；只有 `.deb` 时复制到 `~/Downloads` 并尝试 `pkexec apt-get install`，无 `pkexec` 或失败时给出可直接复制的 `sudo apt install "<路径>"` 命令提示 | 绝不给 arm64 机器下发 `amd64.deb`；找不到匹配架构包时如实报错 |

版本号读取同样按平台正规来源获取：macOS 读 `Info.plist`、Windows 读卸载注册表 `DisplayVersion` 或程序版本信息、AppImage 解析文件名版本号、Linux 包查询 `dpkg-query`（因为 Captae CLI 本身不支持 `--version` 命令）。判断“已安装 Captae”面向桌面 GUI；`cliPath` 单独返回供 `captae probe` 调用。插件“是否为最新”同时比对 `mrds66.py` 和 `_mrds_parser.py` 两个文件的 SHA-256。

<details>
<summary>🗂 <b>仓库目录结构与测试</b></summary>

```text
yt-dlp-mrds66/
├── 一键安装.bat                      # Windows 入口：拉起本地后端并打开安装窗口
├── pyproject.toml                    # 包元数据（version 1.0.1，Python >= 3.11）
├── installer/
│   ├── core.ps1                      # Windows PowerShell 5.1 兼容核心（含 UTF-8 BOM）
│   ├── server.ps1                    # Windows 本地回环 HTTP 服务
│   ├── server.py                     # macOS / Linux 本地回环 HTTP 服务（纯标准库）
│   ├── install.sh                    # macOS / Linux 启动脚本
│   └── ui/                           # 前端（index.html / style.css / app.js）
├── scripts/
│   └── build_release.py              # 本地/CI 可复现构建 plugin zip、portable zip、wheel/sdist 与 SHA256SUMS
├── yt_dlp_plugins/extractor/
│   ├── mrds66.py                     # Mrds66IE 提取器（PoW 解题、选流规范化、重试与移交）
│   └── _mrds_parser.py               # 纯标准库 HTML / JSON-LD / DPlayer 安全解析器
├── tests/                            # 109 项离线测试（另有 1 项默认跳过的联网集成测试）
│   ├── test_parser.py                # SSRF / 非标准 IP / 解析规模边界 / 字段截断与 ID 冲突
│   ├── test_urls.py                  # URL 匹配与非目标链接
│   ├── test_extractor.py             # PoW 解题与重试、h264/h265 选流回退、curl 77 回退、提取器参数
│   ├── test_installer.py             # 选包架构匹配、GUI/CLI 隔离、HTTP API 安全与 PS 5.1 安装端到端
│   └── test_integration.py           # 默认跳过，设 MRDS66_INTEGRATION=1 才跑真实站点
└── .github/workflows/
    ├── test.yml                      # Windows / macOS / Ubuntu × Python 3.11–3.14 测试矩阵 + 脚本检查
    └── release.yml                   # tag 触发自动打包发版（带版本一致性校验）
```

</details>

---

## ❓ 常见问题

- **装完插件后 Captae 还是提示不支持该链接？**  
  先确认你重启的是 **Captae 桌面 GUI**（关主窗口往往会缩到系统托盘，不等于退出 GUI；可直接用安装器里的「重启 Captae」按钮，它会等桌面进程真正重新出现才报成功）。插件探测在 Captae 桌面端通常每次起新 yt-dlp 进程加载用户插件目录，失败结果不会写入桌面 10 分钟成功缓存——所以如果重启后仍失败，多半是**测试链接失效、目标站 PoW 频控或网络未走代理**，请在安装器里换一个当前可访问的文章链接再点「测试链接」。
- **为什么在线验证显示黄色警告（warn）而不是绿色？**  
  安装器会先用 `yt-dlp --dump-single-json` 检查返回结果的 `extractor_key` 是否为 `Mrds66`：若 JSON 确认加载了插件但页面/流拉不下来（如 403 频控、域名失效），只会标黄色警告并说明原因，不会假装绿色成功，也不会再误报成“插件没被加载”让你反复重启 Captae。
- **为什么 `-F` 显示的清晰度是 `unknown`，或者下载下来是 `1280x960`？**  
  页面内嵌的是媒体级 m3u8 播放列表（非主清单），部分码率/分辨率元信息需在拉流时才确定，属于正常现象。
- **为什么 `yt-dlp --list-extractors` 里找不到 `Mrds66`？**  
  yt-dlp 的第三方插件不会出现在该静态列表中；运行 `yt-dlp --verbose --simulate <链接>` 看到 `Extractor Plugins: Mrds66IE` 即表示加载成功。
- **为什么同时用过 `pip` 和安装器后，改插件代码不生效？**  
  yt-dlp 会优先加载用户插件目录里的副本，旧副本会覆盖 `pip` 安装包；建议只保留一种安装方式。
- **Linux/macOS 下中文 `core.ps1` 或脚本编码问题？**  
  Windows 的 `core.ps1` / `server.ps1` 均以 **UTF-8 with BOM** 保存，确保 Windows PowerShell 5.1 不会按 GBK 误读中文；macOS / Linux 走的是纯 Python 标准库的 `installer/server.py`，无此编码问题。

---

## ⚖️ 免责声明与作者

> [!CAUTION]
> - 本项目为纯粹的**开源技术解析研究工具**，仅解析公开页面中的标准播放器配置与 HLS 清单，**不包含任何绕过登录鉴权、付费墙或 DRM 数字版权保护的功能**。PoW 处理仅为自动执行页面公开 JS 原本要求的本地工作量证明计算。
> - 本项目与每日大赛及任何站点运营方均无关联，不提供、不托管、不索引也不分发任何音视频内容。
> - 请仅用于个人学习交流或保存您拥有合法权限的资源，并严格遵守当地法律法规及网站服务条款；因违规使用产生的后果由使用者自行承担。

- **作者**：**Yabuki77**
- **联合开发**：**gemini4neon + deepseek v4.1flash1017**
- **开源协议**：[MIT License](LICENSE)
