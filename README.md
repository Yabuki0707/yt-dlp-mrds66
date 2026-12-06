<div align="center">

# yt-dlp-mrds66

**「yt-dlp 原生扩展 + Captae 桌面插件」双生态每日大赛（mrds66.com）解析方案**  
一次安装，独立 **yt-dlp** 与 **[Captae](https://github.com/sol1560/Captae)** 共用插件目录，双端同步解锁自动解析与下载。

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
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/OS-Windows%20%7C%20macOS%20%7C%20Linux-475569?style=flat-square" alt="Supported OS">
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/License-MIT-16a34a?style=flat-square" alt="MIT License">
  </a>
</p>

<p>
  <a href="https://github.com/Yabuki0707/yt-dlp-mrds66/releases/download/v1.0.0/yt-dlp-mrds66-v1.0.0-portable.zip">
    <img src="https://img.shields.io/badge/%E2%AC%87_%E7%AB%8B%E5%8D%B3%E4%B8%8B%E8%BD%BD%E4%B8%80%E9%94%AE%E5%AE%89%E8%A3%85%E5%8C%85-v1.0.0_Portable-0f766e?style=for-the-badge" alt="立即下载一键安装包">
  </a>
  <a href="https://github.com/sol1560/Captae/releases/latest">
    <img src="https://img.shields.io/badge/%E4%B8%8B%E8%BD%BD_Captae_%E6%A1%8C%E9%9D%A2%E7%AB%AF-Latest-1e293b?style=for-the-badge" alt="下载 Captae 桌面端">
  </a>
  <a href="https://github.com/Yabuki0707/yt-dlp-mrds66/releases/latest">
    <img src="https://img.shields.io/badge/Releases_%E5%85%A8%E9%83%A8%E9%99%84%E4%BB%B6-%E6%9F%A5%E7%9C%8B%E8%AF%A6%E6%83%85-334155?style=for-the-badge&logo=github" alt="查看全部发行版">
  </a>
</p>

[快速上手](#-三步极速上手) · [下载直链](#-下载与发行包说明) · [双生态对比](#-双生态玩法对比) · [验证与命令](#-验证与命令行速查) · [架构原理](#-底层原理与安全设计) · [常见问题](#-常见问题)

</div>

---

> 每日大赛（mrds66）的域名高频轮换、m3u8 签名（`auth_key`）几分钟就过期，直接丢给下载器往往直接报错 `Unsupported URL`。  
> 本项目用不到 20KB 的零侵入代码彻底解决域名识别、回源防缓存、TLS 指纹与多视频清单提取——**装一次，Captae 与独立 yt-dlp 同时可用**。

> [!TIP]
> **零折腾推荐路线**：直接下载上方 **[一键安装包（portable.zip）](https://github.com/Yabuki0707/yt-dlp-mrds66/releases/download/v1.0.0/yt-dlp-mrds66-v1.0.0-portable.zip)**，解压后双击 **`一键安装.bat`**。安装器会自动体检你的电脑环境，连 Captae 没装都能帮你从官方源拉取校验并一路装好。

---

## 🚀 三步极速上手

1. **下载并解压安装包**  
   👉 **[点击直接下载 `yt-dlp-mrds66-v1.0.0-portable.zip`](https://github.com/Yabuki0707/yt-dlp-mrds66/releases/download/v1.0.0/yt-dlp-mrds66-v1.0.0-portable.zip)**（或前往 [Releases 页面](https://github.com/Yabuki0707/yt-dlp-mrds66/releases/latest) 查看全部文件）。
2. **启动图形化安装器**
   - **Windows**：解压后直接双击根目录唯一的 **`一键安装.bat`**。
   - **macOS / Linux**：在解压目录终端执行：
     ```bash
     bash installer/install.sh
     ```
   - 安装器会自动打开独立桌面样式窗口，毫秒级检测本机 **Captae**、**yt-dlp** 与 **插件状态**，在主卡点一下即可全自动安装并验证（关窗后本地后端自动退出，不留后台进程）。
3. **直接开下**
   - **用 Captae**：点击安装器内的「一键重启 Captae」（或手动从系统托盘完全退出重开），粘贴 mrds66 链接直接下载 MP4。
   - **用 yt-dlp**：终端直接执行 `yt-dlp "<mrds66 链接>"` 即可自动解析拉流。

```mermaid
flowchart LR
    A["双击 一键安装.bat<br/>或 bash installer/install.sh"] --> B{"自动体检本机环境"}
    B -->|"未装下载器"| C["自动下载校验 Captae<br/>+ 写入共用插件"]
    B -->|"已有 Captae / yt-dlp"| D["一键写入 / 更新插件<br/>+ 实测连通性验证"]
    C --> E["用户级共用插件目录<br/>yt-dlp/plugins/yt-dlp-mrds66"]
    D --> E
    E --> F["Captae 桌面端<br/>重启即识别 mrds66"]
    E --> G["独立 yt-dlp CLI<br/>直接加载 Mrds66IE"]
```

---

## 📦 下载与发行包说明

| 发行包 | 适用人群 | 获取 / 安装方式 | 直链 |
|---|---|---|---|
| **完整便携安装版** `yt-dlp-mrds66-v1.0.0-portable.zip` | **绝大多数用户（强烈推荐）** | 解压后双击 `一键安装.bat`（macOS / Linux 跑 `bash installer/install.sh`） | **[⬇ 直接下载](https://github.com/Yabuki0707/yt-dlp-mrds66/releases/download/v1.0.0/yt-dlp-mrds66-v1.0.0-portable.zip)** |
| **纯插件包** `yt-dlp-mrds66-v1.0.0-plugin.zip` | 手动部署插件目录的高级用户 | 解压 `yt_dlp_plugins/` 到用户级 `yt-dlp/plugins/yt-dlp-mrds66/` | **[⬇ 直接下载](https://github.com/Yabuki0707/yt-dlp-mrds66/releases/download/v1.0.0/yt-dlp-mrds66-v1.0.0-plugin.zip)** |
| **Python Wheel 包** `yt_dlp_mrds66-1.0.0-py3-none-any.whl` | 纯 `pip` 环境管理用户 | `pip install yt_dlp_mrds66-1.0.0-py3-none-any.whl` | **[⬇ 直接下载](https://github.com/Yabuki0707/yt-dlp-mrds66/releases/download/v1.0.0/yt_dlp_mrds66-1.0.0-py3-none-any.whl)** |
| **源码压缩包** `yt_dlp_mrds66-1.0.0.tar.gz` | 二次开发 / 打包者 | `pip install yt_dlp_mrds66-1.0.0.tar.gz` | **[⬇ 直接下载](https://github.com/Yabuki0707/yt-dlp-mrds66/releases/download/v1.0.0/yt_dlp_mrds66-1.0.0.tar.gz)** |
| **校验清单** `SHA256SUMS.txt` | 安全校验 | 核对以上各包的 SHA-256 摘要 | **[⬇ 查看 / 下载](https://github.com/Yabuki0707/yt-dlp-mrds66/releases/download/v1.0.0/SHA256SUMS.txt)** |

> **关联项目直达**：还没有桌面下载器？前往 **[Captae 官方 Releases](https://github.com/sol1560/Captae/releases/latest)** 或直接用本安装器一键自动安装；命令行依赖 **[yt-dlp](https://github.com/yt-dlp/yt-dlp/releases/latest)**（建议 `2026+` 较新版本）。

---

## ⚡ 双生态玩法对比

| 维度 | Captae 桌面端（新手 / 桌面党首选） | 独立 yt-dlp CLI（技术党 / 自动化首选） |
|---|---|---|
| **交互体验** | 图形界面粘链接即下，支持媒体库分类打标签、转码、剪辑与字幕 | 命令行批量拉流，任意基于 yt-dlp 的前端或 NAS 脚本直接继承能力 |
| **插件生效方式** | 安装器写入共用目录后，点击「一键重启 Captae」立刻生效 | 安装完成后即刻生效，支持 `-F` / `-f` 精细选流 |
| **侵入性** | **零修改**宿主程序，不影响 Captae 或 yt-dlp 各自官方升级 | 卸载时仅删除插件目录，宿主零残留 |

---

## 🛠 验证与命令行速查

```bash
# 1. 验证 Captae 已识别站点（输出包含 "site": "Mrds66"）
captae probe "https://<domain>/archives/123456/" --json

# 2. 验证 yt-dlp 已加载插件（输出包含 Extractor Plugins: Mrds66IE）
yt-dlp --verbose --simulate "https://<domain>/archives/123456/"

# 3. 列出可用流格式（支持 H.264 与 H.265/HEVC 双路）
yt-dlp -F "https://<domain>/archives/123456/"

# 4. 指定编码下载（默认优先 H.264 兼容性最佳；H.265 体积更小）
yt-dlp -f "h264" "https://<domain>/archives/123456/"
yt-dlp -f "h265" "https://<domain>/archives/123456/"

# 5. 调试选项：关闭回源防缓存参数
yt-dlp --extractor-args "mrds66:norefresh" "https://<domain>/archives/123456/"
```

<details>
<summary>📂 <b>查看用户级共用插件目录、无界面 CLI 与测试命令</b></summary>

#### 1. 共用插件目录与卸载方式

| 平台 | 用户级插件目录（Captae 与 yt-dlp 共用） | 卸载方式 |
|---|---|---|
| Windows | `%APPDATA%\yt-dlp\plugins\yt-dlp-mrds66` | 在安装器中点击「卸载每日大赛插件」，或直接删除该目录 |
| macOS | `~/Library/Application Support/yt-dlp/plugins/yt-dlp-mrds66` | 在安装器中点击「卸载每日大赛插件」，或直接删除该目录 |
| Linux | `${XDG_CONFIG_HOME:-~/.config}/yt-dlp/plugins/yt-dlp-mrds66` | 在安装器中点击「卸载每日大赛插件」，或直接删除该目录 |

#### 2. 无界面命令行调用（Windows PowerShell）

```powershell
powershell -ExecutionPolicy Bypass -File .\installer\core.ps1 -Action status          # 输出环境检测 JSON
powershell -ExecutionPolicy Bypass -File .\installer\core.ps1 -Action install-plugin  # 安装/更新插件并验证
powershell -ExecutionPolicy Bypass -File .\installer\core.ps1 -Action install-captae  # 下载校验并安装 Captae + 插件
powershell -ExecutionPolicy Bypass -File .\installer\core.ps1 -Action verify          # 仅做连通性体检
powershell -ExecutionPolicy Bypass -File .\installer\core.ps1 -Action uninstall       # 卸载插件
```

#### 3. pip 本地安装 & 跑单元测试

```bash
# pip 方式安装（注意：请勿与用户插件目录副本并存，否则前者会被覆盖）
pip install .

# 离线单测 & 联网集成测试
pip install -e ".[test]"
pytest
MRDS66_INTEGRATION=1 pytest -m integration
```

</details>

---

## 🧩 底层原理与安全设计

| 痛点 / 安全边界 | 本项目的实现 |
|---|---|
| **域名高频轮换，又不能误伤他站** | 窄匹配 `/archives/<id>` 与 `/video/<id>` 路径，拉取页面后二次校验 `div.dplayer` + `data-config` + `data-video_id`/`data-media_id` 指纹；非目标站点通过 `get_info_extractor(key).extract(url)` 无损移交原内置提取器。 |
| **CDN 缓存导致 `auth_key` 过期** | `_cache_bust()` 基于 `urlsplit`/`urlunsplit` 在 query 段写入纳秒级 `t` 参数强制回源（保留原 query 与 `#fragment`）；m3u8 拉取失败时自动重抓页面重试一次。 |
| **TLS 指纹拦截与 Referer 校验** | 自动检测 yt-dlp 内置 `chrome` impersonation（`curl_cffi` 可用时自动启用），请求清单时携带对应 `Referer`。 |
| **一页多视频 & 结构化元数据** | 完整扫描所有 `div.dplayer`：单视频返回单条目，多视频输出 `multi_video` 播放列表；结合 JSON-LD `VideoObject` 与 OpenGraph 提取标题、封面、时长、发布日期与标签。 |
| **不可信 HTML 输入防护（SSRF / DoS）** | 独立零依赖 `_mrds_parser.py` 限制 JSON 体积、嵌套深度、节点数与字段范围；仅接受公网 HTTP/HTTPS 媒体与封面 URL，显式拒绝 `localhost`、`.local` 及私网/回环 IP。 |
| **本地安装器最小权限与防伪造** | 后端仅绑定 `127.0.0.1` 随机空闲端口，强制校验 `Host` 与单次随机 `X-Token`；下载 Captae 时强制核对官方 `SHA256SUMS.txt`；窗口关闭后自动退出进程。 |

<details>
<summary>🗂 <b>查看仓库目录结构</b></summary>

```text
yt-dlp-mrds66/
├── 一键安装.bat                      # Windows 唯一入口：拉起本地后端并打开独立安装窗口
├── installer/
│   ├── core.ps1                      # Windows 环境探测、下载校验、安装与卸载核心逻辑
│   ├── server.ps1                    # Windows 本地回环 HTTP 服务（零外部依赖）
│   ├── server.py                     # macOS / Linux 本地回环 HTTP 服务（纯标准库）
│   ├── install.sh                    # macOS / Linux 启动脚本
│   └── ui/                           # 图形安装器前端（index.html / style.css / app.js）
├── yt_dlp_plugins/extractor/
│   ├── mrds66.py                     # Mrds66IE 提取器（回源、impersonation、重试与移交）
│   └── _mrds_parser.py               # 纯标准库 HTML / JSON-LD / DPlayer 安全解析器
└── tests/                            # 43 项离线单元测试 + 联网集成测试
```

</details>

---

## ❓ 常见问题

> [!IMPORTANT]
> **装完插件后 Captae 还是提示不支持该链接？**  
> Captae 会在内存中缓存 10 分钟域名探测结果。请直接在安装器里点**「重启 Captae」**，或从系统托盘**彻底退出 Captae** 后重新打开（只关窗口会缩到托盘，不会清缓存）。

- **安装 Captae 时 Windows 弹出蓝色「已保护你的电脑」怎么办？**  
  开源版 Captae 暂未购买商业代码签名证书，本安装器已在下载阶段强制核对官方 `SHA256SUMS.txt`。在蓝色弹框点击 **「更多信息」→「仍要运行」** 即可。
- **为什么 `yt-dlp --list-extractors` 里找不到 `Mrds66`？**  
  yt-dlp 的第三方插件不会列在该静态输出中；运行 `yt-dlp --verbose --simulate <链接>` 看到 `Extractor Plugins: Mrds66IE` 即表示加载成功。
- **为什么同时用过 `pip` 和安装器后，改插件代码不生效？**  
  yt-dlp 会优先加载用户插件目录里的副本，旧副本会覆盖 `pip` 安装包；建议只保留一种安装方式。

---

## ⚖️ 免责声明与作者

> [!CAUTION]
> - 本项目为纯粹的**开源技术解析研究工具**，仅解析公开页面中的标准播放器配置与 HLS 清单，**不包含任何绕过登录鉴权、付费墙或 DRM 数字版权保护的功能**。
> - 本项目与每日大赛及任何站点运营方均无关联，不提供、不托管、不索引也不分发任何音视频内容。
> - 请仅用于个人学习交流或保存您拥有合法权限的资源，并严格遵守当地法律法规及网站服务条款；因违规使用产生的后果由使用者自行承担。

- **作者**：**Yabuki77**
- **联合开发**：**gemini4neon + deepseek v4.1flash1017**
- **开源协议**：[MIT License](LICENSE)
