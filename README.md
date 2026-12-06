# yt-dlp-mrds66

> **深夜想把每日大赛（mrds66）的视频收进硬盘，顺手把日常学习资料也一并归档，结果粘贴进下载器直接给你弹个 `Unsupported URL`？**  
> 每日大赛的域名三天两头换、m3u8 签名几分钟就过期、手动 F12 抓包抓到兴致全无——兄弟萌晚上的刚需，和平时学习资料的本地收藏，不该卡在工具上。
>
> **`yt-dlp-mrds66` 是一套「yt-dlp 原生扩展 + Captae 插件」双生态方案**：一份不到 20KB 的零侵入代码，写进用户插件目录后，**独立 yt-dlp** 和 **[Captae](https://github.com/sol1560/Captae)** 两边同时生效。小白双击即用，极客脚本通吃。

---

## 双生态怎么选？一份插件，两处生效

| 玩法 | 适合谁 | 装完怎么用 | 核心体验 |
|---|---|---|---|
| **Captae 插件生态** | 兄弟萌 / 桌面党 / 懒人党 | 双击 `一键安装.bat`（macOS / Linux 跑 `bash installer/install.sh`），点一下重启 Captae 直接粘链接 | 图形界面一键下、自动分类打标签（深夜放松归一套、学习资料归另一套）、自带转码/剪辑/本地字幕与 MCP |
| **yt-dlp 扩展生态** | 技术党 / 命令行 / 自动化党 | 同样通过一键安装器写入（或 `pip install .`），照常跑 `yt-dlp <链接>` | 纯命令行批量拉流、任意封装了 yt-dlp 的客户端或 NAS 脚本直接继承能力，支持 `-F` / `-f` 精细选流 |

> Captae 内置引擎与独立 yt-dlp 共用同一份用户级插件目录，**装一次，两边同时解锁每日大赛（mrds66）**，不改任何主程序文件，也不影响官方更新。

---

## 兄弟萌三步极速上手（零折腾）

1. **下载本项目**：前往 [GitHub Releases](https://github.com/Yabuki0707/yt-dlp-mrds66/releases/latest) 下载 `yt-dlp-mrds66-v1.0.0-portable.zip` 解压到本地（或 `Code → Download ZIP` / `git clone`）。
2. **双击打开图形化安装器**：
   - **Windows**：直接双击根目录唯一的入口 **`一键安装.bat`**。
   - **macOS / Linux**：在项目根目录终端运行 `bash installer/install.sh`（仅依赖系统自带 Python 3，零第三方包）。
   - 启动后会自动弹出独立桌面样式窗口，**毫秒级自动识别系统与本机环境**（Captae、yt-dlp、每日大赛插件状态与版本），直接给出最合适的一键操作：
     - 未装任何下载器 → **一键下载校验并安装 Captae + 每日大赛插件**（官方 SHA256 校验，弹出向导一路点下一步）
     - 已有 Captae / yt-dlp → **一键安装 / 更新插件** 并自动跑连通性验证
     - 一切就绪 → 支持**一键重启 / 打开 Captae**、**连通性体检**、**打开插件目录**、**修复重装**与**防误触卸载**（关闭窗口后本地后端自动退出，不留常驻进程）
3. **直接开下**：
   - 用 **Captae**：点安装器里的「一键重启 Captae」（或手动从系统托盘完全退出再重开），粘贴每日大赛链接即可下载成完整 MP4。
   - 用 **yt-dlp**：终端直接 `yt-dlp "<每日大赛文章链接>"`，自动解密合并封装。

---

## 技术党看这里：命令行、目录与验证速查

### 无界面命令行调用（可选）

```powershell
# Windows (PowerShell，项目根目录)
powershell -ExecutionPolicy Bypass -File .\installer\core.ps1 -Action status          # 输出环境检测 JSON
powershell -ExecutionPolicy Bypass -File .\installer\core.ps1 -Action install-plugin  # 安装/更新插件并验证
powershell -ExecutionPolicy Bypass -File .\installer\core.ps1 -Action install-captae  # 下载安装 Captae + 插件
powershell -ExecutionPolicy Bypass -File .\installer\core.ps1 -Action verify          # 仅验证连通性
powershell -ExecutionPolicy Bypass -File .\installer\core.ps1 -Action uninstall       # 卸载插件
```

```bash
# 独立 yt-dlp 也支持 pip 本地安装（注意勿与用户插件目录副本并存）
pip install .
```

### 用户级插件目录（Captae 与 yt-dlp 共用）

| 平台 | 插件目录路径 | 卸载方式 |
|---|---|---|
| Windows | `%APPDATA%\yt-dlp\plugins\yt-dlp-mrds66` | 安装器内点击「卸载每日大赛插件」，或直接删除该目录 |
| macOS | `~/Library/Application Support/yt-dlp/plugins/yt-dlp-mrds66` | 安装器内点击「卸载每日大赛插件」，或直接删除该目录 |
| Linux | `${XDG_CONFIG_HOME:-~/.config}/yt-dlp/plugins/yt-dlp-mrds66` | 安装器内点击「卸载每日大赛插件」，或直接删除该目录 |

### 常用验证与选流参数

```bash
# 验证 Captae 识别（输出包含 "site": "Mrds66"）
captae probe "https://<domain>/archives/123456/" --json

# 验证 yt-dlp 插件加载（输出包含 Extractor Plugins: Mrds66IE）
yt-dlp --verbose --simulate "https://<domain>/archives/123456/"

# 仅列出可用格式（H.264 与 HEVC 两路）
yt-dlp -F "https://<domain>/archives/123456/"

# 指定 H.264（默认优先，兼容性最好）或 H.265（HEVC，体积更小）
yt-dlp -f "h264" "https://<domain>/archives/123456/"
yt-dlp -f "h265" "https://<domain>/archives/123456/"

# 调试用：关闭回源缓存刷新参数
yt-dlp --extractor-args "mrds66:norefresh" "https://<domain>/archives/123456/"
```

---

## 底层原理与工程细节（给硬核玩家）

每日大赛页面本身不直接暴露 `.mp4`，而是由私有主题把带时效签名（`auth_key`）的 H.264 / HEVC 两路 HLS 地址序列化在 `div.dplayer` 的 `data-config` 属性中，同时叠加高频轮换域名与 CDN 缓存，导致 yt-dlp 默认的 `GenericIE` 直接报错。

本插件采用**解析器与提取器解耦**设计（核心仅两个文件：`mrds66.py` + 零依赖 `_mrds_parser.py`），逐层处理以下问题：

| 痛点 / 防护 | 本插件的实现 |
|---|---|
| **域名高频轮换，又不能误伤他站** | 窄匹配 6 位数字 ID 的 `/archives/<id>` 与 `/video/<id>` 路径；拉取页面后二次校验 `dplayer` + `data-config` + `data-video_id`/`data-media_id` 指纹；非每日大赛页面通过 `get_info_extractor(key).extract(url)` 无损移交原内置提取器（如 Dailymotion 等），零误伤。 |
| **CDN 缓存导致 `auth_key` 过期** | `_cache_bust()` 基于 `urlsplit`/`urlunsplit` 在 query 段写入纳秒级 `t` 参数强制回源（完整保留原有 query 与 `#fragment`）；m3u8 拉取失败时自动重新抓取页面重试一次。 |
| **TLS 指纹拦截** | 自动检测 yt-dlp 内置的 `chrome` impersonation（`curl_cffi` 可用时生效），并携带 `Referer` 请求 HLS 清单。 |
| **一页多视频与元数据提取** | 完整扫描页面内所有 `div.dplayer` 节点：单视频直接返回条目，多视频输出 `multi_video` 播放列表；结合 JSON-LD `VideoObject` 与 OpenGraph 提取标题、封面、时长、发布时间与中英文逗号标签。 |
| **不可信 HTML 输入防护** | 独立 `_mrds_parser.py` 对 JSON 大小/嵌套深度、播放器数量、标题长度、时长/时间范围全面设限；校验提取的媒体与封面 URL 必须为公网 HTTP/HTTPS，拒绝 `localhost`、`.local` 及私网/回环 IP（防 SSRF）。 |
| **本地安装器安全边界** | 仅绑定 `127.0.0.1` 随机端口，强制校检 `Host` 与每次启动生成的一次性 `X-Token`；下载 Captae 时强制校验官方 `SHA256SUMS.txt`；页面关闭后自动退出。 |
| **DNS 污染 / 出口 IP 限制** | 不篡改系统网络与 DNS，属于网络层职责；使用常规系统代理或 DoH 即可。 |

### 项目结构

```text
yt-dlp-mrds66/
├── 一键安装.bat                      # Windows 唯一入口：拉起本地后端并打开独立安装器窗口
├── installer/
│   ├── core.ps1                      # Windows 环境检测、安装、校验与卸载核心逻辑
│   ├── server.ps1                    # Windows 本地回环 HTTP 服务（零依赖）
│   ├── server.py                     # macOS / Linux 本地回环 HTTP 服务（纯标准库）
│   ├── install.sh                    # macOS / Linux 一键启动入口
│   └── ui/                           # 图形化安装器前端（index.html / style.css / app.js）
├── yt_dlp_plugins/extractor/
│   ├── mrds66.py                     # Mrds66IE 提取器（回源、impersonation、重试与移交）
│   └── _mrds_parser.py               # 纯标准库 HTML / JSON-LD / DPlayer 安全解析器
└── tests/                            # 离线单元测试（含移交与 URL 边界）+ 联网集成测试
```

### 运行测试

```bash
pip install -e ".[test]"
pytest                                       # 离线单元测试（全套秒级完成）
MRDS66_INTEGRATION=1 pytest -m integration   # 联网集成测试
```

---

## 常见问题

- **装完 Captae 还是提示不认识这个网站？**  
  直接在安装器里点「一键重启 Captae」，或从系统托盘**完全退出 Captae** 再重新打开（不要只关闭窗口），重启会清掉内存中的 10 分钟探测缓存。
- **安装 Captae 时 Windows 弹出蓝色「已保护你的电脑」？**  
  Captae 开源安装包目前未购买商业代码签名，安装器已在下载后强制核对官方 `SHA256SUMS.txt`。在蓝色提示框中点「更多信息」→「仍要运行」即可。
- **为什么 `yt-dlp --list-extractors` 里看不到 `Mrds66`？**  
  yt-dlp 的第三方插件默认不会出现在该列表里，运行 `yt-dlp --verbose --simulate <链接>`，看到 `Extractor Plugins: Mrds66IE` 即表示已成功加载。
- **为什么同时用了 pip 和脚本安装后改代码不生效？**  
  yt-dlp 会优先加载用户插件目录里的副本，旧副本会覆盖 pip 安装包；请只保留一种安装方式。

---

## 免责声明与使用边界

- 本项目为纯粹的**开源技术解析研究工具**，仅解析每日大赛（mrds66）公开页面中的标准播放器配置与 HLS 媒体清单，**不包含任何绕过登录鉴权、付费墙或 DRM 数字版权保护的功能**。
- 本项目与每日大赛及任何站点运营方均无关联，不提供、不托管、不索引也不分发任何音视频内容。
- 请仅将本工具用于个人学习交流或保存您拥有合法权限的资源，并严格遵守所在地区法律法规及网站服务条款；因违规使用产生的一切后果由使用者自行承担。

## 作者与致谢

- 作者：**Yabuki77**
- 由 **gemini4neon + deepseek v4.1flash1017** 联合开发

## License

MIT
