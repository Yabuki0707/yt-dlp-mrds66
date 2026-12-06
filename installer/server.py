#!/usr/bin/env python3
"""mrds66 插件安装器本地后端（macOS / Linux，纯标准库，无第三方依赖）。"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import subprocess
import sys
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
PROBE_URL = "https://www.mrds66.com/archives/200543/"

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
    return "1.0.0"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def run_captured(args: list[str], timeout: int = 60) -> tuple[bool, int, str]:
    try:
        r = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return False, r.returncode, r.stdout or ""
    except subprocess.TimeoutExpired:
        return True, -1, ""
    except OSError as e:
        return False, -1, str(e)


def find_captae() -> str:
    tag = get_os_tag()
    candidates: list[Path] = []
    if tag == "mac":
        candidates += [
            Path("/Applications/Captae.app/Contents/MacOS/captae"),
            Path.home() / "Applications/Captae.app/Contents/MacOS/captae",
        ]
    elif tag == "linux":
        candidates += [
            Path("/usr/lib/Captae/captae"),
            Path("/usr/bin/captae"),
            Path.home() / ".local/bin/captae",
        ]
    elif tag == "win":
        local = Path(os.environ.get("LOCALAPPDATA", ""))
        candidates += [local / "Captae/captae.exe", local / "Programs/Captae/captae.exe"]
    found = shutil.which("captae")
    if found:
        candidates.append(Path(found))
    for p in candidates:
        if p.is_file():
            return str(p)
    return ""


def is_captae_running() -> bool:
    tag = get_os_tag()
    try:
        if tag == "win":
            r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq captae.exe"], capture_output=True, text=True, timeout=5)
            return "captae.exe" in (r.stdout or "").lower()
        r = subprocess.run(["pgrep", "-x", "captae"], capture_output=True, timeout=5)
        return r.returncode == 0
    except OSError:
        return False


def find_ytdlp() -> str:
    found = shutil.which("yt-dlp")
    if found:
        return found
    return ""


def get_env_state() -> dict:
    captae = find_captae()
    ytdlp = find_ytdlp()

    captae_ver = ""
    if captae:
        to, _, out = run_captured([captae, "--version"], 8)
        if not to and out.strip():
            m = re.search(r"(\d+\.\d+\.\d+)", out)
            captae_ver = m.group(1) if m else out.strip().splitlines()[0][:24]

    ytdlp_ver = ""
    if ytdlp:
        to, _, out = run_captured([ytdlp, "--version"], 10)
        if not to and out.strip():
            ytdlp_ver = out.strip().splitlines()[0]

    pkg = get_package_dir()
    installed_main = pkg / "yt_dlp_plugins" / "extractor" / "mrds66.py"
    source_main = SOURCE_DIR / "extractor" / "mrds66.py"
    plugin_installed = installed_main.is_file()
    plugin_current = (
        plugin_installed
        and source_main.is_file()
        and sha256_file(installed_main) == sha256_file(source_main)
    )

    return {
        "os": get_os_tag(),
        "arch": platform.machine(),
        "version": get_plugin_version(),
        "captae": {
            "installed": bool(captae),
            "path": captae,
            "version": captae_ver,
            "running": is_captae_running() if captae else False,
        },
        "ytdlp": {"installed": bool(ytdlp), "path": ytdlp, "version": ytdlp_ver},
        "plugin": {
            "installed": plugin_installed,
            "current": plugin_current,
            "path": str(pkg) if plugin_installed else "",
            "targetDir": str(pkg),
        },
    }


class Job:
    def __init__(self, action: str):
        self.id = secrets.token_hex(4)
        self.action = action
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
        self.emit("STEP|verify-captae|验证 Captae 能识别每日大赛")
        self.emit("LOG|正在调用 captae probe 测试解析 mrds66.com…")
        to, _, text = run_captured([exe, "probe", PROBE_URL, "--json"], 90)
        if to:
            self.complete("verify-captae", "warn", "验证超时（网络较慢），重启 Captae 后可再试")
        elif re.search(r'"site"\s*:\s*"Mrds66"', text):
            self.complete("verify-captae", "ok", "Captae 已成功识别站点 Mrds66")
        else:
            for ln in [x for x in text.splitlines() if x.strip()][-4:]:
                self.emit(f"LOG|{ln}")
            self.complete("verify-captae", "warn", "插件已装好，但 Captae 暂未确认识别；完全退出并重启 Captae 后再试")

    def _verify_ytdlp(self, exe: str) -> None:
        self.emit("STEP|verify-ytdlp|验证 yt-dlp 已加载插件")
        self.emit("LOG|正在调用 yt-dlp --verbose --simulate 检测提取器…")
        to, _, text = run_captured([exe, "--verbose", "--simulate", PROBE_URL], 90)
        if to:
            self.complete("verify-ytdlp", "warn", "验证超时（网络较慢），可稍后自行再试")
        elif "Mrds66IE" in text:
            self.complete("verify-ytdlp", "ok", "yt-dlp 已成功加载 Mrds66IE")
        else:
            for ln in [x for x in text.splitlines() if x.strip()][-4:]:
                self.emit(f"LOG|{ln}")
            self.complete("verify-ytdlp", "warn", "yt-dlp 输出中没有 Mrds66IE，请检查是否同时用 pip 装了旧版本")

    def _install_captae(self) -> bool:
        self.emit("STEP|captae-download|下载并校验 Captae 官方安装包")
        tag = get_os_tag()
        arch = platform.machine().lower()
        try:
            self.emit("LOG|正在从 GitHub 获取 Captae 最新版本信息…")
            req = urllib.request.Request(CAPTAE_RELEASE_API, headers={"User-Agent": "yt-dlp-mrds66-installer"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                release = json.loads(resp.read().decode("utf-8"))
            assets = release.get("assets", [])
            if tag == "mac":
                pat = r"\.dmg$"
            else:
                pat = r"\.AppImage$" if arch in ("x86_64", "amd64") else r"\.deb$"
            asset = next((a for a in assets if re.search(pat, a["name"], re.I)), None)
            sums = next((a for a in assets if a["name"] == "SHA256SUMS.txt"), None)
            if not asset:
                raise RuntimeError(f"最新发布里没有适合当前系统（{tag}/{arch}）的安装包")
            if not sums:
                raise RuntimeError("最新发布里缺少 SHA256SUMS.txt，无法校验安装包完整性")

            dl_dir = Path.home() / "Downloads"
            dl_dir.mkdir(parents=True, exist_ok=True)
            dest = dl_dir / asset["name"]
            self.emit(f"LOG|正在下载 Captae {release['tag_name']}（{asset['name']}）到 ~/Downloads …")
            urllib.request.urlretrieve(asset["browser_download_url"], dest)

            self.emit("LOG|下载完成，正在核对官方 SHA256 校验值…")
            with urllib.request.urlopen(sums["browser_download_url"], timeout=30) as resp:
                sum_text = resp.read().decode("utf-8")
            line = next((ln for ln in sum_text.splitlines() if asset["name"] in ln), None)
            if not line:
                raise RuntimeError("SHA256SUMS.txt 里没有这个安装包的校验值")
            expected = line.strip().split()[0].lower()
            if sha256_file(dest) != expected:
                dest.unlink(missing_ok=True)
                raise RuntimeError("SHA256 校验失败，已删除文件")
            self.complete("captae-download", "ok", f"已下载到 {dest} 并通过 SHA256 校验")
        except Exception as e:
            self.complete("captae-download", "fail", str(e))
            return False

        self.emit("STEP|captae-setup|打开 Captae 安装包")
        try:
            if tag == "mac":
                subprocess.Popen(["open", str(dest)])
                self.complete("captae-setup", "warn", "已打开 .dmg：把 Captae 拖进「应用程序」后，点下方「返回首页」重新检测即可")
            else:
                if dest.suffix.lower() == ".appimage":
                    dest.chmod(dest.stat().st_mode | 0o111)
                self.complete("captae-setup", "warn", f"已准备好 {dest}（已赋予执行权限），运行后重新检测即可")
            return True
        except Exception as e:
            self.complete("captae-setup", "warn", f"安装包已保存在 {dest}，请手动打开完成安装（{e}）")
            return True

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
                if state["captae"]["installed"]:
                    plan.append("verify-captae=验证 Captae 能识别每日大赛")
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
                if state["captae"]["installed"]:
                    self._verify_captae(state["captae"]["path"])
                if state["ytdlp"]["installed"]:
                    self._verify_ytdlp(state["ytdlp"]["path"])
                self.emit(f"END|{self.worst}")
                return

            plan: list[str] = []
            if self.action == "install-captae":
                plan += ["captae-download=下载并校验 Captae 官方安装包", "captae-setup=打开 Captae 安装包"]
            plan.append("files=写入插件文件")
            if state["captae"]["installed"]:
                plan.append("verify-captae=验证 Captae 能识别每日大赛")
            if state["ytdlp"]["installed"]:
                plan.append("verify-ytdlp=验证 yt-dlp 已加载插件")
            self.emit("PLAN|" + "|".join(plan))

            if self.action == "install-captae":
                if not self._install_captae():
                    self.emit("END|fail")
                    return
            if not self._write_plugin():
                self.emit("END|fail")
                return
            if state["captae"]["installed"]:
                self._verify_captae(state["captae"]["path"])
            if state["ytdlp"]["installed"]:
                self._verify_ytdlp(state["ytdlp"]["path"])
            if not state["captae"]["installed"] and not state["ytdlp"]["installed"]:
                self.emit("LOG|插件已预装到共用目录，完成 Captae 或 yt-dlp 安装后会自动生效")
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

        def _read_json(self) -> dict:
            length = int(self.headers.get("Content-Length") or "0")
            if length <= 0:
                return {}
            raw = self.rfile.read(length).decode("utf-8")
            return json.loads(raw) if raw.strip() else {}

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
                    since = int((qs.get("since") or ["0"])[0] or 0)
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
            rel = "index.html" if path == "/" else urllib.parse.unquote(path.lstrip("/"))
            full = (ui_root / rel).resolve()
            if ui_root not in full.parents or not full.is_file():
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

            if path == "/api/run":
                body = self._read_json()
                action = str(body.get("action", ""))
                if action not in ("install-plugin", "install-captae", "verify", "uninstall"):
                    self._send_json(400, {"ok": False, "error": "bad action"})
                    return
                if app.job and not app.job.done:
                    self._send_json(409, {"ok": False, "error": "已有任务在运行"})
                    return
                app.job = Job(action)
                app.job.start()
                self._send_json(200, {"ok": True, "id": app.job.id})
                return

            if path == "/api/launch-captae":
                body = self._read_json()
                captae = find_captae()
                if not captae:
                    self._send_json(404, {"ok": False, "error": "未找到 Captae"})
                    return
                tag = get_os_tag()
                if body.get("restart"):
                    if tag == "win":
                        subprocess.run(["taskkill", "/F", "/IM", "captae.exe"], capture_output=True)
                    else:
                        subprocess.run(["pkill", "-x", "captae"], capture_output=True)
                    time.sleep(0.6)
                if tag == "mac":
                    subprocess.Popen(["open", "-a", "Captae"])
                else:
                    subprocess.Popen([captae], start_new_session=True)
                self._send_json(200, {"ok": True})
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
    # 临时创建以分配端口，再绑定真正的 app state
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
