#!/usr/bin/env python3
"""mrds66 插件安装器本地后端（macOS / Linux，纯标准库，无第三方依赖）。"""

from __future__ import annotations

import argparse
import hashlib
import json
import locale
import os
import platform
import plistlib
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
UI_DIR = HERE / "ui"
SOURCE_DIR = REPO_ROOT / "yt_dlp_plugins"
CAPTAE_RELEASE_API = "https://api.github.com/repos/sol1560/Captae/releases/latest"
DEFAULT_PROBE_URLS = (
    "https://www.mrds66.com/archives/200543/",
    "https://bean.crkgmdsbd.cc/archives/193439/",
)

MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".json": "application/json; charset=utf-8",
}


def get_os_tag() -> str:
    s = sys.platform
    if s == "darwin":
        return "mac"
    if s.startswith("win"):
        return "win"
    return "linux"


def get_plugins_root() -> Path:
    override = os.environ.get("MRDS66_PLUGINS_ROOT")
    if override:
        return Path(override)
    tag = get_os_tag()
    if tag == "win":
        return Path(os.environ.get("APPDATA", Path.home())) / "yt-dlp" / "plugins"
    if tag == "mac":
        return Path.home() / "Library" / "Application Support" / "yt-dlp" / "plugins"
    xdg = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(xdg) / "yt-dlp" / "plugins"


def get_package_dir() -> Path:
    return get_plugins_root() / "yt-dlp-mrds66"


def get_plugin_version() -> str:
    pyproject = REPO_ROOT / "pyproject.toml"
    if pyproject.is_file():
        m = re.search(r'(?m)^version\s*=\s*"([^"]+)"', pyproject.read_text("utf-8"))
        if m:
            return m.group(1)
    return "1.0.1"


def get_default_probe_urls() -> list[str]:
    multi = os.environ.get("MRDS66_PROBE_URLS", "").strip()
    if multi:
        urls = [u.strip() for u in multi.split(",") if u.strip()]
        if urls:
            return urls
    single = os.environ.get("MRDS66_PROBE_URL", "").strip()
    return [single] if single else list(DEFAULT_PROBE_URLS)


def validate_probe_url(value: object) -> bool:
    if not isinstance(value, str) or not value or len(value) > 2048:
        return False
    if any(ord(ch) <= 32 for ch in value):
        return False
    try:
        parts = urllib.parse.urlsplit(value)
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and bool(parts.hostname)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def run_captured(args: list[str], timeout: int = 60) -> tuple[bool, int, str]:
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    try:
        r = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
        )
        return False, r.returncode, r.stdout or ""
    except subprocess.TimeoutExpired:
        return True, -1, ""
    except OSError as e:
        return False, -1, str(e)


def _mac_bundle_from_path(path: Path) -> Path | None:
    parts = path.parts
    for i, part in enumerate(parts):
        if part.lower().endswith(".app"):
            return Path(*parts[: i + 1])
    return None


def _linux_user_appimage(home: Path) -> Path:
    return home / ".local" / "share" / "captae" / "Captae.AppImage"


def _find_captae_cli_candidates(tag: str, home: Path, env: dict[str, str]) -> list[Path]:
    """CLI sidecar executable (`captae` / `captae.exe`) used ONLY for probe."""
    candidates: list[Path] = []
    if tag == "mac":
        for base in (Path("/Applications"), home / "Applications"):
            candidates.append(base / "Captae.app" / "Contents" / "MacOS" / "captae")
    elif tag == "linux":
        candidates += [
            Path("/usr/lib/Captae/captae"),
            Path("/usr/bin/captae"),
            home / ".local" / "bin" / "captae",
        ]
    else:
        local = Path(env.get("LOCALAPPDATA", str(home / "AppData/Local")))
        candidates += [local / "Captae" / "captae.exe", local / "Programs" / "Captae" / "captae.exe"]
    return candidates


def _find_captae_gui_candidates(tag: str, home: Path, env: dict[str, str]) -> list[Path]:
    """Desktop GUI target (`captae-desktop` / `captae-desktop.exe` / .app / AppImage)."""
    candidates: list[Path] = []
    if tag == "mac":
        candidates += [
            Path("/Applications/Captae.app/Contents/MacOS/captae-desktop"),
            home / "Applications" / "Captae.app" / "Contents" / "MacOS" / "captae-desktop",
        ]
    elif tag == "linux":
        candidates += [
            _linux_user_appimage(home),
            Path("/usr/bin/captae-desktop"),
            Path("/usr/lib/Captae/captae-desktop"),
            Path("/opt/Captae/captae-desktop"),
            home / ".local" / "bin" / "captae-desktop",
        ]
        downloads = home / "Downloads"
        if downloads.is_dir():
            try:
                for p in sorted(downloads.glob("*.AppImage")):
                    if "captae" in p.name.lower():
                        candidates.append(p)
            except OSError:
                pass
    else:
        local = Path(env.get("LOCALAPPDATA", str(home / "AppData/Local")))
        candidates += [
            local / "Captae" / "captae-desktop.exe",
            local / "Programs" / "Captae" / "captae-desktop.exe",
        ]
        pf = env.get("ProgramFiles")
        if pf:
            candidates.append(Path(pf) / "Captae" / "captae-desktop.exe")
        for info in _windows_captae_uninstall_entries():
            loc = info.get("install_location")
            icon = info.get("display_icon", "")
            if loc:
                candidates.append(Path(loc) / "captae-desktop.exe")
            if icon and icon.lower().endswith("captae-desktop.exe"):
                candidates.append(Path(icon))
    return candidates


def _windows_captae_uninstall_entries() -> list[dict[str, str]]:
    if not sys.platform.startswith("win"):
        return []
    import winreg

    result: list[dict[str, str]] = []
    roots = (
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
    )
    access = getattr(winreg, "KEY_READ", 0) | getattr(winreg, "KEY_WOW64_64KEY", 0)
    for hive, sub in roots:
        try:
            with winreg.OpenKey(hive, sub, 0, access) as root:
                for i in range(winreg.QueryInfoKey(root)[0]):
                    try:
                        name = winreg.EnumKey(root, i)
                        with winreg.OpenKey(hive, sub + "\\" + name, 0, access) as key:
                            vals = {}
                            for field in ("DisplayName", "InstallLocation", "DisplayIcon", "DisplayVersion"):
                                try:
                                    vals[field], _ = winreg.QueryValueEx(key, field)
                                except OSError:
                                    pass
                            if "captae" in str(vals.get("DisplayName", "")).lower():
                                result.append({
                                    "install_location": str(vals.get("InstallLocation", "")).strip().strip('"'),
                                    "display_icon": str(vals.get("DisplayIcon", "")).split(",")[0].strip().strip('"'),
                                    "version": str(vals.get("DisplayVersion", "")).strip(),
                                })
                    except OSError:
                        continue
        except OSError:
            continue
    return result


def _first_file(candidates: list[Path]) -> Path | None:
    for p in candidates:
        try:
            if p.is_file():
                return p
        except OSError:
            continue
    return None


def find_captae_cli() -> str:
    """Locate the `captae` command-line sidecar for `probe` calls."""
    tag = get_os_tag()
    home = Path.home()
    candidates = _find_captae_cli_candidates(tag, home, os.environ)
    which_name = "captae.exe" if tag == "win" else "captae"
    found = shutil.which(which_name)
    if found and Path(found).name.lower() in ("captae", "captae.exe"):
        candidates.append(Path(found))
    hit = _first_file(candidates)
    return str(hit) if hit else ""


def find_captae() -> str:
    """Backward-compatible alias: path of the `captae` CLI probe executable."""
    return find_captae_cli()


def find_captae_gui() -> str:
    """Locate the desktop GUI executable / AppImage (never the `captae` CLI)."""
    tag = get_os_tag()
    home = Path.home()
    candidates = _find_captae_gui_candidates(tag, home, os.environ)
    if tag != "mac":
        found = shutil.which("captae-desktop.exe" if tag == "win" else "captae-desktop")
        if found:
            candidates.append(Path(found))
    hit = _first_file(candidates)
    return str(hit) if hit else ""


def _mac_app_bundle(gui_path: str) -> Path | None:
    if not gui_path:
        return None
    p = Path(gui_path)
    return _mac_bundle_from_path(p)


def _captae_version(gui: str, cli: str) -> str:
    tag = get_os_tag()
    if tag == "mac":
        bundle = _mac_app_bundle(gui)
        if bundle:
            plist = bundle / "Contents" / "Info.plist"
            try:
                data = plistlib.loads(plist.read_bytes())
                ver = str(data.get("CFBundleShortVersionString") or "").strip()
                if ver:
                    return ver
            except (OSError, ValueError):
                pass
    elif tag == "win":
        for entry in _windows_captae_uninstall_entries():
            if entry.get("version"):
                return entry["version"]
    if gui and gui.lower().endswith(".appimage"):
        m = re.search(r"(\d+\.\d+\.\d+)", Path(gui).name)
        if m:
            return m.group(1)
    if tag == "linux" and shutil.which("dpkg-query"):
        to, code, out = run_captured(["dpkg-query", "-W", "-f=${Version}", "captae"], 4)
        if not to and code == 0:
            m = re.search(r"(\d+\.\d+\.\d+)", out)
            if m:
                return m.group(1)
    return ""


def _linux_gui_pids() -> list[int]:
    """PIDs on Linux whose executable is captae-desktop (or our AppImage)."""
    pids: list[int] = []
    proc = Path("/proc")
    if not proc.is_dir():
        return pids
    my_pid = os.getpid()
    appimage = _linux_user_appimage(Path.home())
    try:
        entries = list(proc.iterdir())
    except OSError:
        return pids
    for entry in entries:
        if not entry.name.isdigit() or int(entry.name) == my_pid:
            continue
        try:
            target = os.readlink(entry / "exe").replace(" (deleted)", "")
            base = Path(target).name.lower()
            if base.startswith("captae-desktop") or target == str(appimage):
                pids.append(int(entry.name))
        except OSError:
            continue
    return pids


def _decode_console_bytes(raw: bytes) -> str:
    for enc in ("mbcs", locale.getpreferredencoding(False), "utf-8"):
        try:
            return raw.decode(enc, errors="replace")
        except LookupError:
            continue
    return raw.decode("utf-8", errors="replace")


def is_captae_running() -> bool:
    """Check whether the desktop GUI (not the `captae` CLI sidecar) is running."""
    tag = get_os_tag()
    try:
        if tag == "win":
            r = subprocess.run(
                ["tasklist", "/FI", "IMAGENAME eq captae-desktop.exe", "/NH"],
                capture_output=True,
                timeout=5,
            )
            out = _decode_console_bytes(r.stdout)
            return "captae-desktop.exe" in out.lower()
        r = subprocess.run(["pgrep", "-x", "captae-desktop"], capture_output=True, timeout=5)
        if r.returncode == 0:
            return True
        if tag == "linux" and _linux_gui_pids():
            return True
        if tag == "mac":
            r2 = subprocess.run(
                ["pgrep", "-f", "Captae.app/Contents/MacOS/captae-desktop"],
                capture_output=True,
                timeout=5,
            )
            return r2.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False
    return False


def stop_captae_gui(timeout: float = 6.0) -> bool:
    """Stop ONLY the desktop GUI processes, leaving `captae` CLI sidecars alive."""
    tag = get_os_tag()
    if not is_captae_running():
        return True
    deadline = time.monotonic() + timeout
    try:
        if tag == "win":
            subprocess.run(["taskkill", "/IM", "captae-desktop.exe"], capture_output=True, timeout=10)
            grace = min(deadline, time.monotonic() + 3.0)
            while time.monotonic() < grace and is_captae_running():
                time.sleep(0.2)
            if is_captae_running():
                subprocess.run(["taskkill", "/F", "/IM", "captae-desktop.exe"], capture_output=True, timeout=10)
        elif tag == "linux":
            pids = _linux_gui_pids()
            for pid in pids:
                try:
                    os.kill(pid, signal.SIGTERM)
                except OSError:
                    pass
            subprocess.run(["pkill", "-x", "captae-desktop"], capture_output=True, timeout=5)
            while time.monotonic() < deadline and is_captae_running():
                time.sleep(0.2)
            for pid in _linux_gui_pids():
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
        else:
            subprocess.run(["pkill", "-x", "captae-desktop"], capture_output=True, timeout=5)
            while time.monotonic() < deadline and is_captae_running():
                time.sleep(0.2)
            if is_captae_running():
                subprocess.run(["pkill", "-9", "-x", "captae-desktop"], capture_output=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass

    end = time.monotonic() + max(0.5, timeout - 2.0)
    while time.monotonic() < end and is_captae_running():
        time.sleep(0.2)
    return not is_captae_running()


def manage_captae_launch(restart: bool = False, wait_seconds: float = 8.0) -> tuple[bool, str]:
    """Launch or restart the desktop GUI and confirm a real GUI process appears."""
    tag = get_os_tag()
    gui = find_captae_gui()
    if not gui:
        return False, "未找到 Captae 桌面主程序（captae-desktop），请先安装 Captae 桌面端"

    running = is_captae_running()
    if running and not restart:
        return True, ""

    if restart and running:
        if not stop_captae_gui():
            return False, "结束 Captae 桌面进程超时，请手动从系统托盘退出后重试"

    devnull = open(os.devnull, "wb")  # noqa: SIM115 - closed by child spawn lifetime via Popen close
    try:
        if tag == "mac":
            bundle = _mac_app_bundle(gui)
            cmd = ["open", str(bundle)] if bundle else ["open", "-a", "Captae"]
            subprocess.Popen(cmd, stdout=devnull, stderr=devnull, close_fds=True)
        else:
            kwargs: dict = {"cwd": str(Path(gui).parent), "stdout": devnull, "stderr": devnull, "close_fds": True}
            if tag != "win":
                kwargs["start_new_session"] = True
            subprocess.Popen([gui], **kwargs)
    except OSError as e:
        return False, f"启动 Captae 桌面端失败：{e}"
    finally:
        devnull.close()

    deadline = time.monotonic() + wait_seconds
    while time.monotonic() < deadline:
        if is_captae_running():
            return True, ""
        time.sleep(0.25)
    return False, "已发出启动命令，但未检测到 Captae 桌面进程（captae-desktop）在运行"


def find_ytdlp() -> str:
    found = shutil.which("yt-dlp")
    return found or ""


def get_env_state() -> dict:
    gui = find_captae_gui()
    cli = find_captae_cli()
    ytdlp = find_ytdlp()

    captae_ver = _captae_version(gui, cli)
    ytdlp_ver = ""
    if ytdlp:
        to, code, out = run_captured([ytdlp, "--version"], 10)
        if not to and code == 0 and out.strip():
            ytdlp_ver = out.strip().splitlines()[0]

    pkg = get_package_dir()
    installed_main = pkg / "yt_dlp_plugins" / "extractor" / "mrds66.py"
    plugin_installed = installed_main.is_file()
    tracked_files = ("extractor/mrds66.py", "extractor/_mrds_parser.py")
    plugin_current = plugin_installed and all(
        (pkg / "yt_dlp_plugins" / rel).is_file()
        and (SOURCE_DIR / rel).is_file()
        and sha256_file(pkg / "yt_dlp_plugins" / rel) == sha256_file(SOURCE_DIR / rel)
        for rel in tracked_files
    )

    return {
        "os": get_os_tag(),
        "arch": platform.machine(),
        "version": get_plugin_version(),
        "captae": {
            "installed": bool(gui),
            "path": gui,
            "guiPath": gui,
            "cliPath": cli,
            "version": captae_ver,
            "running": is_captae_running(),
        },
        "ytdlp": {"installed": bool(ytdlp), "path": ytdlp, "version": ytdlp_ver},
        "plugin": {
            "installed": plugin_installed,
            "current": plugin_current,
            "path": str(pkg) if plugin_installed else "",
            "targetDir": str(pkg),
        },
    }


def _normalize_arch(machine: str) -> str:
    a = (machine or "").lower()
    if a in ("x86_64", "amd64", "x64"):
        return "x64"
    if a in ("arm64", "aarch64"):
        return "arm64"
    return a


def _asset_arch(name: str) -> str | None:
    low = name.lower()
    if any(k in low for k in ("aarch64", "arm64")):
        return "arm64"
    if any(k in low for k in ("x86_64", "amd64", "x64")):
        return "x64"
    return None


def select_captae_asset(assets: list[dict], tag: str, machine_arch: str) -> dict:
    """Pick a release asset matching BOTH OS and CPU architecture."""
    arch = _normalize_arch(machine_arch)
    dmgs = [a for a in assets if str(a.get("name", "")).lower().endswith(".dmg")]
    appimages = [a for a in assets if str(a.get("name", "")).lower().endswith(".appimage")]
    debs = [a for a in assets if str(a.get("name", "")).lower().endswith(".deb")]

    if tag == "mac":
        for d in dmgs:
            if _asset_arch(d["name"]) == arch:
                return d
        unlabeled = [d for d in dmgs if _asset_arch(d["name"]) is None]
        if unlabeled and arch == "arm64":
            return unlabeled[0]
        raise RuntimeError(f"最新 Captae 发布里没有匹配 macOS {arch} 的 .dmg 安装包")

    # Linux (and fallback win handled separately): prefer AppImage, then .deb, strictly by arch.
    for app in appimages:
        a_arch = _asset_arch(app["name"])
        if a_arch == arch or (a_arch is None and arch == "x64"):
            return app
    for deb in debs:
        if _asset_arch(deb["name"]) == arch:
            return deb
    raise RuntimeError(f"最新 Captae 发布里没有匹配 Linux {arch} 架构的安装包")


def select_captae_windows_setup(assets: list[dict]) -> dict:
    asset = next((a for a in assets if re.search(r"_x64-setup\.exe$", str(a.get("name", "")), re.I)), None)
    if not asset:
        raise RuntimeError("最新 Captae 发布里没有 Windows x64 安装包")
    return asset


def expected_sha256(sum_text: str, asset_name: str) -> str:
    for line in sum_text.splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and parts[-1].lstrip("*") == asset_name:
            digest = parts[0].lower()
            if re.fullmatch(r"[0-9a-f]{64}", digest):
                return digest
    raise RuntimeError(f"SHA256SUMS.txt 里没有找到 {asset_name} 对应的有效校验值")


def _fetch_text(url: str, timeout: int = 30, max_bytes: int = 4_000_000) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "yt-dlp-mrds66-installer"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise RuntimeError("响应内容过大，已中止下载")
    return data.decode("utf-8", errors="replace")


def _download_file(url: str, dest: Path, timeout: int = 60, max_bytes: int = 2_000_000_000) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "yt-dlp-mrds66-installer"})
    tmp = dest.with_name(dest.name + f".part-{os.getpid()}")
    total = 0
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, tmp.open("wb") as out:
            while True:
                chunk = resp.read(1024 * 256)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise RuntimeError("下载文件超过体积上限，已中止")
                out.write(chunk)
        os.replace(tmp, dest)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def _setup_step_label(tag: str) -> str:
    if tag == "mac":
        return "安装 Captae 到应用程序目录"
    if tag == "linux":
        return "安装 AppImage / 准备安装包"
    return "运行 Captae 官方安装程序"


class Job:
    def __init__(self, action: str, probe_url: str = ""):
        self.id = secrets.token_hex(4)
        self.action = action
        self.probe_urls = [probe_url] if probe_url else get_default_probe_urls()
        self.lines: list[str] = []
        self.done = False
        self.exit_code: int | None = None
        self.worst = "ok"
        self.lock = threading.Lock()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def emit(self, line: str) -> None:
        clean = re.sub(r"[\r\n]+", " ", line)
        with self.lock:
            self.lines.append(clean)

    def complete(self, sid: str, status: str, msg: str) -> None:
        self.emit(f"DONE|{sid}|{status}|{msg}")
        if status == "fail":
            self.worst = "fail"
        elif status == "warn" and self.worst == "ok":
            self.worst = "warn"

    def start(self) -> None:
        self.thread.start()

    def _write_plugin(self) -> bool:
        self.emit("STEP|files|写入插件文件")
        try:
            if not (SOURCE_DIR / "extractor" / "mrds66.py").is_file():
                raise RuntimeError(f"找不到插件源文件：{SOURCE_DIR}")
            pkg = get_package_dir()
            target = pkg / "yt_dlp_plugins"
            pkg.mkdir(parents=True, exist_ok=True)
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(SOURCE_DIR, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            self.emit(f"LOG|已写入 {target}")
            self.complete("files", "ok", "插件文件已写入共用插件目录")
            return True
        except Exception as e:
            self.complete("files", "fail", str(e))
            return False

    def _verify_captae(self, exe: str) -> None:
        self.emit("STEP|verify-captae|验证 Captae 能识别目标页面")
        if not exe:
            self.complete("verify-captae", "warn", "未找到 Captae 命令行 probe 组件；可直接重启桌面端粘贴链接测试，或运行 yt-dlp 验证")
            return
        details: list[str] = []
        for url in self.probe_urls:
            self.emit(f"LOG|正在用 {Path(exe).name} probe 测试：{url}")
            to, code, text = run_captured([exe, "probe", url, "--json"], 90)
            if to:
                details.append(f"{url} 超时")
                continue
            if re.search(r'"site"\s*:\s*"Mrds66"', text):
                self.complete("verify-captae", "ok", f"Captae 已成功识别目标页面（{url}）")
                return
            clean_lines = [x for x in text.splitlines() if x.strip() and '"site"' not in x]
            tail = clean_lines[-1][:160] if clean_lines else f"退出码 {code}"
            details.append(f"{url}：{tail}")
        for d in details[-3:]:
            self.emit(f"LOG|{d}")
        self.complete(
            "verify-captae",
            "warn",
            "插件已写入，但测试链接暂时未能被识别（可能是链接失效、域名轮换或网络返回 403/503）。可在安装器里填入当前能打开的链接再测",
        )

    def _verify_ytdlp(self, exe: str | list[str]) -> None:
        self.emit("STEP|verify-ytdlp|验证 yt-dlp 已加载插件")
        candidates = [exe] if isinstance(exe, str) else list(exe)
        candidates = [c for c in candidates if c]
        for candidate in candidates:
            self.emit(f"LOG|检查 yt-dlp：{candidate}")
            for url in self.probe_urls:
                self.emit(f"LOG|正在调用 yt-dlp 解析测试：{url}")
                cmd = [candidate, "--no-update", "--encoding", "utf-8", "--no-warnings", "--skip-download", "--dump-single-json", url]
                to, code, text = run_captured(cmd, 90)
                if not to and code == 0 and re.search(r'"extractor_key"\s*:\s*"Mrds66"', text):
                    self.complete("verify-ytdlp", "ok", f"yt-dlp 已加载 Mrds66IE 并成功解析（{Path(candidate).parent.name} · {url}）")
                    return
                self.emit(f"LOG|{url} 本次解析未返回 Mrds66（退出码 {code}）")

        check_url = self.probe_urls[0] if self.probe_urls else DEFAULT_PROBE_URLS[0]
        loaded_plugin = False
        for candidate in candidates:
            to, _, verbose_text = run_captured(
                [candidate, "--no-update", "--encoding", "utf-8", "--verbose", "--simulate", check_url], 30,
            )
            if not to and "Mrds66IE" in verbose_text:
                loaded_plugin = True
                break
        if loaded_plugin:
            self.complete(
                "verify-ytdlp",
                "warn",
                "已确认 yt-dlp 加载了 Mrds66IE，但测试链接当前未返回可播放流（可能是测试域名失效或网络 403/503），可在安装器填入当前可用链接复检",
            )
        else:
            self.complete("verify-ytdlp", "warn", "未在 yt-dlp 输出中确认 Mrds66IE，请检查是否用 pip 另装过旧副本或指定了 --no-plugin")

    def _install_captae_mac_dmg(self, dmg: Path) -> Path:
        mount_dir = Path(tempfile.mkdtemp(prefix="mrds66-dmg-"))
        attached = False
        staging: Path | None = None
        backup: Path | None = None
        try:
            to, code, out = run_captured(
                ["hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", str(mount_dir), str(dmg)], 60,
            )
            if to or code != 0:
                raise RuntimeError(f"挂载 dmg 失败：{out.strip()[-160:]}")
            attached = True

            apps = [p for p in mount_dir.glob("*.app") if "captae" in p.name.lower()]
            if not apps:
                raise RuntimeError("dmg 中未找到 Captae.app")
            app_src = apps[0]

            app_dir = Path("/Applications")
            if not (app_dir.is_dir() and os.access(app_dir, os.W_OK)):
                app_dir = Path.home() / "Applications"
            app_dir.mkdir(parents=True, exist_ok=True)
            dest_app = app_dir / app_src.name

            staging = app_dir / f".{app_src.name}.installing-{os.getpid()}"
            if staging.exists():
                shutil.rmtree(staging)
            self.emit(f"LOG|正在复制 {app_src.name} 到 {app_dir} …")
            shutil.copytree(app_src, staging, symlinks=True)

            if dest_app.exists():
                backup = app_dir / f".{app_src.name}.backup-{os.getpid()}"
                if backup.exists():
                    shutil.rmtree(backup)
                os.replace(dest_app, backup)
            try:
                os.replace(staging, dest_app)
                staging = None
            except Exception:
                if backup and backup.exists() and not dest_app.exists():
                    os.replace(backup, dest_app)
                raise
            if backup and backup.exists():
                shutil.rmtree(backup, ignore_errors=True)
            return dest_app
        finally:
            if staging and staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
            if attached:
                to, code, _ = run_captured(["hdiutil", "detach", str(mount_dir), "-quiet"], 30)
                if to or code != 0:
                    run_captured(["hdiutil", "detach", str(mount_dir), "-force", "-quiet"], 30)
            shutil.rmtree(mount_dir, ignore_errors=True)

    def _install_captae_linux_appimage(self, src: Path) -> Path:
        appimage = _linux_user_appimage(Path.home())
        appimage.parent.mkdir(parents=True, exist_ok=True)
        tmp = appimage.with_name(f"Captae.AppImage.installing-{os.getpid()}")
        shutil.copy2(src, tmp)
        tmp.chmod(0o755)
        os.replace(tmp, appimage)

        desktop_dir = Path.home() / ".local" / "share" / "applications"
        try:
            desktop_dir.mkdir(parents=True, exist_ok=True)
            exec_escaped = str(appimage).replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%")
            desktop_file = desktop_dir / "captae.desktop"
            desktop_file.write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=Captae\n"
                f'Exec="{exec_escaped}"\n'
                f"Path={appimage.parent}\n"
                "Icon=captae\n"
                "Categories=Network;AudioVideo;\n"
                "Terminal=false\n",
                encoding="utf-8",
            )
            desktop_file.chmod(0o644)
            if shutil.which("update-desktop-database"):
                run_captured(["update-desktop-database", str(desktop_dir)], 15)
        except OSError as e:
            self.emit(f"LOG|创建桌面启动项时跳过（不影响直接运行）：{e}")
        return appimage

    def _install_captae(self) -> bool:
        self.emit("STEP|captae-download|下载并校验 Captae 官方安装包")
        tag = get_os_tag()
        arch = platform.machine()
        dl_dir = Path.home() / "Downloads"
        tmp_dir = Path(tempfile.mkdtemp(prefix="mrds66-captae-"))
        dest: Path | None = None
        try:
            self.emit("LOG|正在从 GitHub 获取 Captae 最新版本信息…")
            release = json.loads(_fetch_text(CAPTAE_RELEASE_API, timeout=30))
            assets = release.get("assets", [])
            if tag == "win":
                asset = select_captae_windows_setup(assets)
            else:
                asset = select_captae_asset(assets, tag, arch)
            sums = next((a for a in assets if a.get("name") == "SHA256SUMS.txt"), None)
            if not sums:
                raise RuntimeError("最新发布里缺少 SHA256SUMS.txt，无法校验安装包完整性")

            dest = tmp_dir / asset["name"]
            self.emit(f"LOG|正在下载 Captae {release.get('tag_name', '')}（{asset['name']}）…")
            _download_file(asset["browser_download_url"], dest)

            self.emit("LOG|下载完成，正在核对官方 SHA256 校验值…")
            sum_text = _fetch_text(sums["browser_download_url"], timeout=30)
            expected = expected_sha256(sum_text, asset["name"])
            if sha256_file(dest) != expected:
                dest.unlink(missing_ok=True)
                raise RuntimeError("SHA256 校验失败，已删除文件")
            self.complete("captae-download", "ok", f"已下载 {asset['name']} 并通过 SHA256 校验")
        except Exception as e:
            self.complete("captae-download", "fail", str(e))
            shutil.rmtree(tmp_dir, ignore_errors=True)
            return False

        setup_label = _setup_step_label(tag)
        self.emit(f"STEP|captae-setup|{setup_label}")
        try:
            if tag == "mac":
                try:
                    app_path = self._install_captae_mac_dmg(dest)
                    self.complete("captae-setup", "ok", f"已安装到 {app_path}（首次打开如受系统安全提示请按提示确认）")
                except Exception as e:
                    dl_dir.mkdir(parents=True, exist_ok=True)
                    fallback = dl_dir / dest.name
                    shutil.move(str(dest), str(fallback))
                    self.complete("captae-setup", "warn", f"自动装入失败（{e}），dmg 已保留在 {fallback}，请手动拖入应用程序")
                return True

            if tag == "linux":
                if dest.suffix.lower() == ".appimage":
                    appimage = self._install_captae_linux_appimage(dest)
                    self.complete("captae-setup", "ok", f"已安装 AppImage 到 {appimage} 并创建应用菜单入口")
                    return True
                # .deb package: needs package manager; never fake a permission claim.
                dl_dir.mkdir(parents=True, exist_ok=True)
                fallback = dl_dir / dest.name
                shutil.copy2(dest, fallback)
                if shutil.which("pkexec"):
                    self.emit("LOG|正在通过 pkexec 请求系统权限安装 .deb（请在弹窗中确认）…")
                    to, code, out = run_captured(["pkexec", "apt-get", "install", "-y", str(fallback)], 300)
                    if not to and code == 0 and find_captae_gui():
                        self.complete("captae-setup", "ok", "已通过系统包管理器安装 Captae")
                    else:
                        self.complete("captae-setup", "warn", f"已下载 deb 到 {fallback}，但未自动完成安装；可执行 sudo apt install \"{fallback}\"")
                else:
                    self.complete("captae-setup", "warn", f"已下载 deb 到 {fallback}；当前环境无 pkexec，请手动执行 sudo apt install \"{fallback}\"")
                return True

            # Windows fallback when someone runs server.py directly.
            subprocess.Popen([str(dest)], cwd=str(tmp_dir))
            self.complete("captae-setup", "warn", "已启动官方安装向导，请完成安装后重新检测")
            return True
        except Exception as e:
            self.complete("captae-setup", "warn", f"安装包已下载到 {tmp_dir / dest.name}，请手动完成安装（{e}）")
            return True
        finally:
            if tag in ("mac", "linux"):
                shutil.rmtree(tmp_dir, ignore_errors=True)

    def _run(self) -> None:
        try:
            if self.action == "uninstall":
                self.emit("PLAN|remove=移除每日大赛插件")
                self.emit("STEP|remove|移除每日大赛插件")
                pkg = get_package_dir()
                if pkg.exists():
                    shutil.rmtree(pkg)
                    self.complete("remove", "ok", "插件已移除，Captae 和 yt-dlp 本体不受影响")
                else:
                    self.complete("remove", "ok", "插件本来就没有安装")
                self.emit(f"END|{self.worst}")
                return

            state = get_env_state()

            if self.action == "verify":
                plan = ["check-files=检查插件文件完整性"]
                if find_captae_cli():
                    plan.append("verify-captae=验证 Captae 能识别目标页面")
                if state["ytdlp"]["installed"]:
                    plan.append("verify-ytdlp=验证 yt-dlp 已加载插件")
                self.emit("PLAN|" + "|".join(plan))
                self.emit("STEP|check-files|检查插件文件完整性")
                if not state["plugin"]["installed"]:
                    self.complete("check-files", "fail", "尚未安装插件，请先返回首页执行安装")
                    self.emit("END|fail")
                    return
                if not state["plugin"]["current"]:
                    self.complete("check-files", "warn", "检测到已安装的插件不是最新版本，建议返回首页一键更新")
                else:
                    self.complete("check-files", "ok", "插件文件完整且为最新版本")
                cli = find_captae_cli()
                if cli:
                    self._verify_captae(cli)
                ytdlp_exes = state["ytdlp"].get("paths") or ([state["ytdlp"]["path"]] if state["ytdlp"]["path"] else [])
                if ytdlp_exes:
                    self._verify_ytdlp(ytdlp_exes)
                self.emit(f"END|{self.worst}")
                return

            plan: list[str] = []
            want_verify_captae = self.action == "install-captae" or bool(state["captae"]["cliPath"])
            want_verify_ytdlp = bool(state["ytdlp"]["installed"])
            if self.action == "install-captae":
                plan += [
                    "captae-download=下载并校验 Captae 官方安装包",
                    f"captae-setup={_setup_step_label(get_os_tag())}",
                ]
            plan.append("files=写入插件文件")
            if want_verify_captae:
                plan.append("verify-captae=验证 Captae 能识别目标页面")
            if want_verify_ytdlp:
                plan.append("verify-ytdlp=验证 yt-dlp 已加载插件")
            self.emit("PLAN|" + "|".join(plan))

            if self.action == "install-captae":
                if not self._install_captae():
                    self.emit("END|fail")
                    return
            if not self._write_plugin():
                self.emit("END|fail")
                return

            # Re-read state AFTER installs so newly installed Captae / yt-dlp are verified.
            fresh = get_env_state()
            if want_verify_captae:
                cli = fresh["captae"]["cliPath"] or find_captae_cli()
                if cli:
                    self._verify_captae(cli)
                else:
                    self.complete("verify-captae", "warn", "未找到 Captae 命令行组件，跳过在线验证（插件文件已写入）")
            ytdlp_exes = fresh["ytdlp"].get("paths") or ([fresh["ytdlp"]["path"]] if fresh["ytdlp"]["path"] else [])
            if want_verify_ytdlp or ytdlp_exes:
                if ytdlp_exes:
                    self._verify_ytdlp(ytdlp_exes)
                else:
                    self.complete("verify-ytdlp", "warn", "未找到 yt-dlp 可执行文件，跳过在线验证（插件文件已写入）")
            elif want_verify_ytdlp:
                self.complete("verify-ytdlp", "warn", "未找到 yt-dlp 可执行文件，跳过在线验证（插件文件已写入）")
            if not fresh["captae"]["installed"] and not fresh["ytdlp"]["installed"]:
                self.emit("LOG|插件已预装到标准目录，之后安装 Captae 或 yt-dlp 也会自动生效")
            self.emit(f"END|{self.worst}")
        except Exception as e:
            self.emit(f"LOG|未预期错误：{e}")
            self.emit("END|fail")
        finally:
            self.exit_code = 0
            self.done = True


class AppState:
    def __init__(self, host_header: str, token: str):
        self.host_header = host_header
        self.token = token
        self.job: Job | None = None
        self.closing_since: float | None = None
        self.last_request = time.monotonic()
        self.stop_event = threading.Event()


def make_handler(app: AppState):
    ui_root = UI_DIR.resolve()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:  # noqa: A002
            pass

        def _send_bytes(self, status: int, ctype: str, data: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _send_json(self, status: int, obj: dict) -> None:
            self._send_bytes(status, "application/json; charset=utf-8", json.dumps(obj, ensure_ascii=False).encode("utf-8"))

        def _read_json(self) -> dict | None:
            try:
                length = int(self.headers.get("Content-Length") or "0")
            except ValueError:
                return None
            if length < 0 or length > 65536:
                return None
            if length == 0:
                return {}
            try:
                raw = self.rfile.read(length).decode("utf-8")
                data = json.loads(raw) if raw.strip() else {}
            except (UnicodeDecodeError, ValueError):
                return None
            return data if isinstance(data, dict) else None

        def _check_origin_and_token(self, parsed: urllib.parse.ParseResult, need_token: bool) -> bool:
            if self.headers.get("Host") != app.host_header:
                self._send_json(403, {"ok": False, "error": "bad host"})
                return False
            if need_token:
                qs = urllib.parse.parse_qs(parsed.query)
                tok = self.headers.get("X-Token") or (qs.get("t") or [""])[0]
                if tok != app.token:
                    self._send_json(403, {"ok": False, "error": "bad token"})
                    return False
            return True

        def do_GET(self) -> None:  # noqa: N802
            app.last_request = time.monotonic()
            app.closing_since = None
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path

            if path.startswith("/api/"):
                if not self._check_origin_and_token(parsed, True):
                    return
                if path == "/api/status":
                    self._send_json(200, {"ok": True, "state": get_env_state()})
                    return
                if path == "/api/job":
                    qs = urllib.parse.parse_qs(parsed.query)
                    jid = (qs.get("id") or [""])[0]
                    try:
                        since = max(0, int((qs.get("since") or ["0"])[0] or 0))
                    except ValueError:
                        since = 0
                    if not app.job or app.job.id != jid:
                        self._send_json(404, {"ok": False, "error": "no such job"})
                        return
                    with app.job.lock:
                        lines = app.job.lines[since:]
                        nxt = len(app.job.lines)
                    self._send_json(200, {"ok": True, "lines": lines, "next": nxt, "done": app.job.done, "exitCode": app.job.exit_code})
                    return
                self._send_json(404, {"ok": False})
                return

            if not self._check_origin_and_token(parsed, False):
                return
            try:
                rel = "index.html" if path == "/" else urllib.parse.unquote(path.lstrip("/"))
                full = (ui_root / rel).resolve()
                if ui_root not in full.parents or not full.is_file():
                    self._send_bytes(404, "text/plain; charset=utf-8", b"Not found")
                    return
            except (OSError, ValueError):
                self._send_bytes(404, "text/plain; charset=utf-8", b"Not found")
                return
            ctype = MIME.get(full.suffix.lower(), "application/octet-stream")
            if full.suffix.lower() == ".html":
                text = full.read_text("utf-8").replace("{{TOKEN}}", app.token)
                self._send_bytes(200, ctype, text.encode("utf-8"))
            else:
                self._send_bytes(200, ctype, full.read_bytes())

        def do_POST(self) -> None:  # noqa: N802
            app.last_request = time.monotonic()
            app.closing_since = None
            parsed = urllib.parse.urlsplit(self.path)
            path = parsed.path
            if not self._check_origin_and_token(parsed, True):
                return

            body = self._read_json()
            if body is None:
                self._send_json(400, {"ok": False, "error": "invalid json body"})
                return

            if path == "/api/run":
                action = str(body.get("action", ""))
                if action not in ("install-plugin", "install-captae", "verify", "uninstall"):
                    self._send_json(400, {"ok": False, "error": "bad action"})
                    return
                raw_probe = body.get("probeUrl")
                probe_url = ""
                if raw_probe is not None and str(raw_probe).strip():
                    probe_url = str(raw_probe).strip()
                    if not validate_probe_url(probe_url):
                        self._send_json(400, {"ok": False, "error": "测试链接格式不正确（仅支持合法的 http/https 链接）"})
                        return
                if app.job and not app.job.done:
                    self._send_json(409, {"ok": False, "error": "已有任务在运行"})
                    return
                app.job = Job(action, probe_url=probe_url)
                app.job.start()
                self._send_json(200, {"ok": True, "id": app.job.id})
                return

            if path == "/api/launch-captae":
                ok, err = manage_captae_launch(bool(body.get("restart")))
                self._send_json(200, {"ok": ok, "error": err})
                return

            if path == "/api/open-dir":
                pkg = get_package_dir()
                root_dir = get_plugins_root()
                target = pkg if pkg.exists() else (root_dir if root_dir.exists() else None)
                if not target:
                    self._send_json(404, {"ok": False, "error": "插件目录尚未创建"})
                    return
                tag = get_os_tag()
                if tag == "mac":
                    subprocess.Popen(["open", str(target)])
                elif tag == "win":
                    subprocess.Popen(["explorer.exe", str(target)])
                else:
                    subprocess.Popen(["xdg-open", str(target)])
                self._send_json(200, {"ok": True, "path": str(target)})
                return

            if path == "/api/bye":
                app.closing_since = time.monotonic()
                self._send_json(200, {"ok": True})
                return

            if path == "/api/quit":
                self._send_json(200, {"ok": True})
                app.stop_event.set()
                return

            self._send_json(404, {"ok": False})

    return Handler


def main() -> int:
    parser = argparse.ArgumentParser(description="mrds66 installer local server")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()

    token = secrets.token_hex(16)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), BaseHTTPRequestHandler)
    port = server.server_address[1]
    host_header = f"127.0.0.1:{port}"
    app = AppState(host_header, token)
    server.RequestHandlerClass = make_handler(app)  # type: ignore[assignment]
    server.timeout = 0.3

    url = f"http://{host_header}/"
    print(f"mrds66 installer: {url}", flush=True)
    if not args.no_browser:
        webbrowser.open(url)

    def watchdog() -> None:
        while not app.stop_event.is_set():
            now = time.monotonic()
            job_running = bool(app.job and not app.job.done)
            if app.closing_since and (now - app.closing_since) > 4.0 and not job_running:
                app.stop_event.set()
                break
            if (now - app.last_request) > 1800 and not job_running:
                app.stop_event.set()
                break
            time.sleep(0.3)
        server.shutdown()

    threading.Thread(target=watchdog, daemon=True).start()
    try:
        server.serve_forever(poll_interval=0.3)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
