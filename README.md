# yt-dlp-mrds66

> **深夜想把每日大赛（mrds66）的视频收进硬盘，顺手把日常学习资料也一并归档，结果粘贴进下载器直接给你弹个 `Unsupported URL`？**  
> 每日大赛的域名三天两头换、m3u8 签名几分钟就过期、手动 F12 抓包抓到兴致全无——兄弟萌晚上的刚需，和平时学习资料的本地收藏，不该卡在工具上。
>
> **`yt-dlp-mrds66` 是一套「yt-dlp 原生扩展 + Captae 插件」双生态方案**：一份不到 20KB 的零侵入代码，写进用户插件目录后，**独立 yt-dlp** 和 **[Captae](https://github.com/sol1560/Captae)** 两边同时生效。小白双击即用，极客脚本通吃。

---

## 双生态怎么选？一份插件，两处生效

| 玩法 | 适合谁 | 装完怎么用 | 核心体验 |
|---|---|---|---|
| **Captae 插件生态** | 兄弟萌 / 桌面党 / 懒人党 | 双击 `install-captae.bat`（或跑 `.sh`），重启 Captae 直接粘链接 | 图形界面一键下、自动分类打标签（深夜放松归一套、学习资料归另一套）、自带转码/剪辑/本地字幕与 MCP |
| **yt-dlp 扩展生态** | 技术党 / 命令行 / 自动化党 | 双击 `install-ytdlp.bat`（或 `pip install .`），照常跑 `yt-dlp <链接>` | 纯命令行批量拉流、任意封装了 yt-dlp 的客户端或 NAS 脚本直接继承能力，支持 `-F` / `-f` 精细选流 |

> Captae 内置引擎与独立 yt-dlp 共用同一份用户级插件目录，**装一次，两边同时解锁每日大赛（mrds66）**，不改任何主程序文件，也不影响官方更新。

---

## 兄弟萌三步极速上手（零折腾）

1. **下载本项目**：前往 [GitHub Releases](https://github.com/Yabuki0707/yt-dlp-mrds66/releases/latest) 下载便携包解压到本地（或 `Code → Download ZIP` / `git clone`）。
2. **环境体检 + 一键选择安装**：
   - **Windows 最快方式**：直接双击根目录的 **`一键安装.bat`**——会自动识别系统、检测本机是否安装了 **Captae**、**独立 yt-dlp** 与 **mrds66 插件**，给出清晰编号菜单（`安装 Captae + 插件` / `仅装 Captae 插件` / `装独立 yt-dlp 插件` / `双生态共享安装` / `打开一键安装.html` / `卸载`），按回车即可走推荐方案。
   - **可视化向导页面**：双击根目录的 **[`一键安装.html`](一键安装.html)**，自动识别系统，支持一键导入/切换 **Captae / yt-dlp / 插件** 状态并智能推荐、生成对应方案命令。
   - **macOS / Linux**：在项目根目录终端运行 `bash ./install.sh`，同样会自动体检本机环境并弹出交互选择菜单。
3. **直接开下**：
   - 用 **Captae**：先从系统托盘**完全退出并重启 Captae**（清掉内存探测缓存），把每日大赛文章链接贴进去即可下载成完整 MP4。
   - 用 **yt-dlp**：终端直接 `yt-dlp "<每日大赛文章链接>"`，自动解密合并封装。

---

## 技术党看这里：安装、命令与卸载速查

### 本地脚本安装

```powershell
# Windows (PowerShell，项目根目录)
powershell -ExecutionPolicy Bypass -File .\install.ps1                         # 交互式：体检环境并选方案
powershell -ExecutionPolicy Bypass -File .\install.ps1 -CheckOnly              # 仅检测 Captae / yt-dlp / 插件状态
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Action captae-and-plugin  # 安装 Captae + 插件
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Action ytdlp-plugin       # 安装独立 yt-dlp 插件
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Action uninstall          # 卸载插件
```

```bash
# macOS / Linux (项目根目录)
bash ./install.sh                         # 交互式：体检环境并选方案
bash ./install.sh --check                 # 仅检测 Captae / yt-dlp / 插件状态
bash ./install.sh --action captae-and-plugin
bash ./install.sh --action ytdlp-plugin
bash ./install.sh --action uninstall

# 独立 yt-dlp 也支持 pip 本地安装（注意勿与用户插件目录副本并存）
pip install .
```

### 插件目录与一键卸载

| 平台 | 用户级插件目录（Captae 与 yt-dlp 共用） | 卸载命令 |
|---|---|---|
| Windows | `%APPDATA%\yt-dlp\plugins\yt-dlp-mrds66` | `powershell -ExecutionPolicy Bypass -File .\install-captae.ps1 -Uninstall` |
| macOS | `~/Library/Application Support/yt-dlp/plugins/yt-dlp-mrds66` | `bash ./install-captae.sh --uninstall` |
| Linux | `${XDG_CONFIG_HOME:-~/.config}/yt-dlp/plugins/yt-dlp-mrds66` | `bash ./install-captae.sh --uninstall` |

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
| **DNS 污染 / 出口 IP 限制** | 不篡改系统网络与 DNS，属于网络层职责；使用常规系统代理或 DoH 即可。 |

### 项目结构

```text
yt-dlp-mrds66/
├── 一键安装.html                     # 本地单页一键安装前端（零依赖，自动检测指引，双击即用）
├── 一键安装.bat                      # Windows 双击自动检测 Captae / yt-dlp 并安装
├── install.{ps1,sh}                  # 跨平台自动检测与安装脚本（支持 -CheckOnly / --check）
├── install-captae.{bat,ps1,sh}       # Captae 定向安装与验证脚本
├── install-ytdlp.{bat,ps1,sh}        # 独立 yt-dlp 定向安装与验证脚本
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
  请从系统托盘**完全退出 Captae** 再重新打开（不要只关闭窗口），重启会清掉内存中的 10 分钟探测缓存。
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
