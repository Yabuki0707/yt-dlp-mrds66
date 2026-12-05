# yt-dlp-mrds66

> **深夜好不容易翻到想收藏的宝藏，结果粘贴进下载器直接报错 `Unsupported URL`？**  
> 域名隔三差五就换、直链几分钟过期、手动 F12 抓 m3u8 抓到兴致全无——兄弟们晚上的刚需，不该卡在工具上。  
> 一份不到 20KB 的零侵入扩展，让 **Captae** 与 **yt-dlp** 直接认出每日大赛与它的随机镜像域名，粘贴链接、一键落盘成完整 MP4，省心又低调。

---

## 为什么做这个插件

这类私有主题站点通常不直接暴露视频文件，而是把带有短时效签名的 H.264 / HEVC 两路 HLS 地址藏在 `div.dplayer` 的 `data-config` 属性里，且前端页面受 CDN 缓存影响极易拿到过期签名，导致 yt-dlp 默认的通用提取器直接报错。

`yt-dlp-mrds66` 用极简、解耦的方式补齐这条解析链路：

- **免抓包直下 MP4**：把文章页链接直接丢给 Captae 或 yt-dlp，自动解析播放清单并交给 yt-dlp 原生 HLS 引擎完成解密、分片合并与封装。
- **自动回源续签**：请求页面时自动绕开 CDN 旧缓存获取最新有效签名；遇到播放地址失效自动重抓页面重试一次。
- **不绑死域名，不误伤他站**：仅匹配 6 位数字 ID 的 `/archives/<id>` 与 `/video/<id>` 路径，并通过页面播放器指纹二次确认；非目标页面自动无损交回原内置提取器。
- **H.264 / HEVC 双路任选**：两路清晰度一并提取，默认优先兼容性最好的 H.264，也可按需指定 `-f h265`。
- **一页多视频 + 完整元数据**：单页多个播放器自动拆成播放列表，同时提取标题、封面、时长、发布时间与标签。
- **纯用户目录隔离**：不修改 Captae 或 yt-dlp 本体，不影响官方版本更新，卸载只需删掉单个文件夹。

---

## 快速安装（下载本项目后）

先下载并解压本仓库（或 `git clone` 到本地），然后任选以下方式：

### 方式一：打开本地一键引导页（推荐）

直接双击根目录的 [`index.html`](index.html)，即可在页面内自由切换 **Captae / 独立 yt-dlp** 与 **Windows / macOS & Linux**，一键复制对应的安装、验证、卸载命令或 Agent 托管指令。

### 方式二：直接运行根目录安装脚本

**给 Captae 安装：**
- **Windows**：直接双击根目录的 `install-captae.bat`，或在根目录 PowerShell 运行：
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\install-captae.ps1
  ```
- **macOS / Linux**：
  ```bash
  bash ./install-captae.sh
  ```
- 装完后请**从托盘完全退出并重启 Captae**（清掉内存探测缓存），直接粘贴文章链接即可。

**给独立 yt-dlp 安装：**
- **Windows**：直接双击根目录的 `install-ytdlp.bat`，或在根目录 PowerShell 运行：
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\install-ytdlp.ps1
  ```
- **macOS / Linux**：
  ```bash
  bash ./install-ytdlp.sh
  ```
- 也可使用 pip 本地安装：`pip install .`（注意不要与用户插件目录副本并存，否则用户目录副本会优先覆盖）。

### 插件目录与卸载

| 系统 | 插件目录 | 一键卸载 |
|---|---|---|
| Windows | `%APPDATA%\yt-dlp\plugins\yt-dlp-mrds66` | `powershell -ExecutionPolicy Bypass -File .\install-captae.ps1 -Uninstall` |
| macOS | `~/Library/Application Support/yt-dlp/plugins/yt-dlp-mrds66` | `bash ./install-captae.sh --uninstall` |
| Linux | `${XDG_CONFIG_HOME:-~/.config}/yt-dlp/plugins/yt-dlp-mrds66` | `bash ./install-captae.sh --uninstall` |

---

## 常用命令

```bash
# 验证 Captae 识别（输出包含 "site": "Mrds66"）
captae probe "https://<domain>/archives/123456/" --json

# 验证独立 yt-dlp 加载（输出包含 Extractor Plugins: Mrds66IE）
yt-dlp --verbose --simulate "https://<domain>/archives/123456/"

# 查看可用格式
yt-dlp -F "https://<domain>/archives/123456/"

# 指定 H.264（默认）或 H.265（体积更小）
yt-dlp -f "h264" "https://<domain>/archives/123456/"
yt-dlp -f "h265" "https://<domain>/archives/123456/"

# 调试：关闭回源刷新参数
yt-dlp --extractor-args "mrds66:norefresh" "https://<domain>/archives/123456/"
```

## 常见问题

- **为什么 `--list-extractors` 里看不到？**  
  yt-dlp 的第三方插件不会列在 `--list-extractors` 中，使用 `--verbose` 看到 `Extractor Plugins: Mrds66IE` 即表示已成功加载。
- **装完 Captae 仍提示无法识别？**  
  请彻底退出 Captae 再重新打开，不要仅关闭主窗口。
- **网络连通性或 DNS 异常？**  
  本插件不修改系统网络或 DNS 配置；请自行通过系统代理、DoH 等常规网络方式处理。

## 开发与测试

```bash
pip install -e ".[test]"
pytest                                       # 离线单元测试
MRDS66_INTEGRATION=1 pytest -m integration   # 联网集成测试
```

## 免责声明与使用边界

- 本项目为纯粹的**开源技术解析研究插件**，仅解析公开页面中的标准播放器配置与 HLS 媒体清单，**不包含任何绕过登录鉴权、付费墙或 DRM 数字版权保护的功能**。
- 本项目与任何目标站点及运营方均无关联，不提供、不托管、不索引也不分发任何音视频内容。
- 请仅将本工具用于学习交流或下载您拥有合法权限的内容，并严格遵守所在地区法律法规及目标网站的服务条款；因违规使用产生的一切后果由使用者自行承担。

## 作者与致谢

- 作者：**Yabuki77**
- 由 **gemini4neon + deepseek v4.1flash1017** 联合开发

## License

MIT
