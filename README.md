# yt-dlp-mrds66

> **深夜想把每日大赛（mrds66）的视频收进硬盘，顺手把日常的学习资料也一站式归档，结果粘贴进下载器直接给你弹个 `Unsupported URL`？**  
> 每日大赛的域名隔三差五就换、直链几分钟过期、手动 F12 抓 m3u8 抓到兴致全无——兄弟们晚上的刚需与平时学习资料的本地留存，不该卡在工具上。  
> **本插件 + [Captae](https://github.com/sol1560/Captae)**，专治每日大赛（mrds66）下载难题：零侵入一键安装，粘贴文章链接直接下成完整 MP4，自动分类入库、离线随时看。

---

## 这套组合拳能干嘛（每日大赛插件 + Captae）

**第一步：用本插件打通每日大赛（mrds66）解析**
- **免抓包直下 MP4**：把每日大赛的文章页链接直接贴进 Captae 或 yt-dlp，自动提取页面里 `div.dplayer` 的播放器配置，交给原生 HLS 引擎完成解密、分片合并与封装。
- **自动回源续签**：绕开每日大赛的 CDN 旧缓存拿最新有效签名；遇到 m3u8 失效自动重抓页面重试一次，告别下到一半 403。
- **每日大赛随机镜像域名通用**：只匹配 6 位文章 ID 的 `/archives/<id>` 与 `/video/<id>`，并用页面播放器指纹确认是每日大赛页面；站方换域名不用改插件，非每日大赛页面自动无损交回原提取器。
- **H.264 / HEVC 双路任选**：默认优先兼容性最好的 H.264，想省硬盘空间也能选 HEVC（`-f h265`）。
- **一页多视频自动拆条**：每日大赛单页含多个播放器时自动拆成播放列表逐条下载，并自动保留标题、封面、时长与标签。

**第二步：用 Captae 统一管理你的深夜收藏与学习资料**
- **本地媒体库归档**：下载完自动留在自己硬盘里，按分类和标签整理（深夜放松归一套、教程/课程/学习资料归另一套，井井有条）。
- **剪辑、转格式与字幕一条龙**：学习资料还能在 Captae 里直接生成本地字幕、按台词搜索片段、转 MP3 听播客或剪出精华片段。
- **纯用户目录隔离**：本插件不改 Captae 本体、不影响自动更新，不想用了删掉一个文件夹就干干净净。

---

## 三步上手（下载本项目后一键装完）

1. 先把本仓库下载并解压到本地（或 `git clone`）。
2. 双击根目录的 **[`index.html`](index.html)** 打开本地一键引导页，按你的宿主（`Captae` / `独立 yt-dlp`）与系统（`Windows` / `macOS & Linux`）切换并一键复制命令；或者直接运行下面对应脚本。
3. **从托盘彻底退出并重启 Captae**，把链接粘贴进去就能直接下。

### Windows（最快：双击 `.bat`）

- 给 **Captae** 安装：直接双击根目录的 `install-captae.bat`，或在根目录 PowerShell 运行：
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\install-captae.ps1
  ```
- 给 **独立 yt-dlp** 安装：直接双击根目录的 `install-ytdlp.bat`，或在根目录 PowerShell 运行：
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\install-ytdlp.ps1
  ```

### macOS / Linux

```bash
# 给 Captae 安装
bash ./install-captae.sh

# 给独立 yt-dlp 安装
bash ./install-ytdlp.sh
```

> 独立 yt-dlp 也支持在根目录执行 `pip install .`，但不要和用户插件目录副本同时存在（用户目录副本会优先覆盖）。

### 插件目录与一键卸载

| 系统 | 插件目录 | 卸载命令 |
|---|---|---|
| Windows | `%APPDATA%\yt-dlp\plugins\yt-dlp-mrds66` | `powershell -ExecutionPolicy Bypass -File .\install-captae.ps1 -Uninstall` |
| macOS | `~/Library/Application Support/yt-dlp/plugins/yt-dlp-mrds66` | `bash ./install-captae.sh --uninstall` |
| Linux | `${XDG_CONFIG_HOME:-~/.config}/yt-dlp/plugins/yt-dlp-mrds66` | `bash ./install-captae.sh --uninstall` |

---

## 常用命令速查

```bash
# 1. 验证 Captae 已识别插件（输出包含 "site": "Mrds66"）
captae probe "https://<domain>/archives/123456/" --json

# 2. 验证独立 yt-dlp 已加载插件（输出包含 Extractor Plugins: Mrds66IE）
yt-dlp --verbose --simulate "https://<domain>/archives/123456/"

# 3. 查看该页面有哪些清晰度/编码可选
yt-dlp -F "https://<domain>/archives/123456/"

# 4. 指定 H.264（兼容性最好，默认）或 H.265（更省空间）
yt-dlp -f "h264" "https://<domain>/archives/123456/"
yt-dlp -f "h265" "https://<domain>/archives/123456/"
```

## 常见问题

- **装完 Captae 还是提示不认识链接？**  
  请从系统托盘**完全退出 Captae** 再重新打开（不要只点关闭窗口），重启会清掉 10 分钟内存探测缓存。
- **为什么 `yt-dlp --list-extractors` 里看不到？**  
  yt-dlp 的第三方插件默认不出现在该列表里，用 `--verbose` 看到 `Extractor Plugins: Mrds66IE` 即已生效。
- **遇到网络不通或 DNS 异常？**  
  本插件不修改系统网络与 DNS 设置，使用常规系统代理或 DoH 即可。

## 开发与测试

```bash
pip install -e ".[test]"
pytest                                       # 离线单元测试
MRDS66_INTEGRATION=1 pytest -m integration   # 联网集成测试
```

## 免责声明与使用边界

- 本项目为纯粹的**开源技术解析研究插件**，仅解析每日大赛（mrds66）公开页面中的标准播放器配置与 HLS 媒体清单，**不包含任何绕过登录鉴权、付费墙或 DRM 数字版权保护的功能**。
- 本项目与每日大赛及任何站点运营方均无关联，不提供、不托管、不索引也不分发任何音视频内容。
- 请仅将本工具用于个人学习交流或保存您拥有合法权限的资源，并严格遵守所在地区法律法规及网站服务条款；因违规使用产生的一切后果由使用者自行承担。

## 作者与致谢

- 作者：**Yabuki77**
- 由 **gemini4neon + deepseek v4.1flash1017** 联合开发

## License

MIT
