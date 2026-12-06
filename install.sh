#!/usr/bin/env bash
# Auto-detects macOS / Linux environment (Captae, standalone yt-dlp, mrds66 plugin),
# launches the local auto-check web wizard (--ui) or interactive CLI menu, and verifies.
#
#   bash ./install.sh --ui
#   bash ./install.sh
#   bash ./install.sh --check
#   bash ./install.sh --action captae-and-plugin

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]:-.}")" 2>/dev/null && pwd || pwd)"
SOURCE="$ROOT/yt_dlp_plugins"
REMOTE_BASE="https://raw.githubusercontent.com/Yabuki0707/yt-dlp-mrds66/main/yt_dlp_plugins"
CAPTAE_RELEASE_API="https://api.github.com/repos/sol1560/Captae/releases/latest"
CAPTAE_RELEASE_URL="https://github.com/sol1560/Captae/releases/latest"

OS_RAW="$(uname -s)"
if [ "$OS_RAW" = "Darwin" ]; then
    OS_KEY="mac"
    CONFIG_ROOT="$HOME/Library/Application Support/yt-dlp"
else
    OS_KEY="linux"
    CONFIG_ROOT="${XDG_CONFIG_HOME:-$HOME/.config}/yt-dlp"
fi
PACKAGE_DIR="$CONFIG_ROOT/plugins/yt-dlp-mrds66"
TARGET="$PACKAGE_DIR/yt_dlp_plugins"
PROBE_URL="https://www.mrds66.com/archives/200543/"

ACTION=""
UI=0
CHECK_ONLY=0
CHECK_JSON=0
UNINSTALL=0
SKIP_VERIFY=0
REMOTE=0
CAPTAE=""
YT_DLP=""

usage() {
    cat <<'EOF'
Usage: install.sh [--ui] [--action MODE] [--check] [--check-json] [--uninstall] [--skip-verify]
  --ui            Launch 一键安装.html connected to real local auto-check
  --action MODE   auto | captae-and-plugin | captae-plugin | ytdlp-plugin | all-shared | uninstall
  --check         Detect Captae / yt-dlp / plugin status only
  --check-json    Print compact JSON detection status
  --uninstall     Remove the installed plugin directory
  --skip-verify   Skip post-install verification
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --ui) UI=1; shift ;;
        --action) ACTION="${2:-}"; shift 2 ;;
        --check) CHECK_ONLY=1; shift ;;
        --check-json) CHECK_JSON=1; shift ;;
        --uninstall) UNINSTALL=1; shift ;;
        --skip-verify) SKIP_VERIFY=1; shift ;;
        --captae) CAPTAE="${2:-}"; shift 2 ;;
        --yt-dlp) YT_DLP="${2:-}"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done

bold() { printf '\033[1m%s\033[0m\n' "$*"; }
ok() { printf '\033[32m%s\033[0m\n' "$*"; }
warn() { printf '\033[33m%s\033[0m\n' "$*"; }
info() { printf '\033[36m%s\033[0m\n' "$*"; }

detect_env() {
    CAPTAE_FOUND="$CAPTAE"
    if [ -z "$CAPTAE_FOUND" ]; then
        candidates=(
            "$(command -v captae 2>/dev/null || true)"
            "/Applications/Captae.app/Contents/MacOS/captae"
            "$HOME/Applications/Captae.app/Contents/MacOS/captae"
            "/usr/lib/Captae/captae"
            "/usr/bin/captae"
            "$HOME/.local/bin/captae"
        )
        for candidate in "${candidates[@]}"; do
            if [ -n "$candidate" ] && [ -x "$candidate" ]; then
                CAPTAE_FOUND="$candidate"
                break
            fi
        done
    fi

    YT_DLP_FOUND="$YT_DLP"
    if [ -z "$YT_DLP_FOUND" ]; then
        YT_DLP_FOUND="$(command -v yt-dlp 2>/dev/null || true)"
    fi

    PLUGIN_INSTALLED=0
    [ -f "$TARGET/extractor/mrds66.py" ] && PLUGIN_INSTALLED=1
}

json_escape() { printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'; }

print_json() {
    local c_bool="false" y_bool="false" p_bool="false"
    [ -n "$CAPTAE_FOUND" ] && c_bool="true"
    [ -n "$YT_DLP_FOUND" ] && y_bool="true"
    [ "$PLUGIN_INSTALLED" -eq 1 ] && p_bool="true"
    printf '{"os":"%s","arch":"%s","captaeInstalled":%s,"captaePath":"%s","ytdlpInstalled":%s,"ytdlpPath":"%s","pluginInstalled":%s,"pluginPath":"%s"}\n' \
        "$OS_KEY" "$(uname -m)" "$c_bool" "$(json_escape "$CAPTAE_FOUND")" "$y_bool" "$(json_escape "$YT_DLP_FOUND")" "$p_bool" "$(json_escape "$( [ "$PLUGIN_INSTALLED" -eq 1 ] && printf '%s' "$PACKAGE_DIR" || printf '' )")"
}

show_summary() {
    bold "==> Detecting local environment"
    echo "  [OS]     $OS_RAW ($(uname -m))"
    if [ -n "$CAPTAE_FOUND" ]; then ok "  [FOUND]  Captae       : $CAPTAE_FOUND"; else warn "  [MISS]   Captae       : Not installed"; fi
    if [ -n "$YT_DLP_FOUND" ]; then ok "  [FOUND]  yt-dlp       : $YT_DLP_FOUND"; else warn "  [MISS]   yt-dlp       : Not found"; fi
    if [ "$PLUGIN_INSTALLED" -eq 1 ]; then ok "  [FOUND]  mrds66 plugin: $PACKAGE_DIR"; else warn "  [MISS]   mrds66 plugin: Not installed ($PACKAGE_DIR)"; fi
}

install_plugin_files() {
    if [ ! -f "$SOURCE/extractor/mrds66.py" ]; then
        bold "==> Fetching plugin files from GitHub"
        REMOTE=1
        SOURCE="$(mktemp -d)"
        for file in __init__.py extractor/__init__.py extractor/mrds66.py extractor/_mrds_parser.py; do
            mkdir -p "$SOURCE/$(dirname "$file")"
            curl -fsSL "$REMOTE_BASE/$file" -o "$SOURCE/$file"
        done
    fi
    bold "==> Installing shared plugin to $TARGET"
    mkdir -p "$TARGET"
    find "$TARGET" -mindepth 1 -delete
    cp -R "$SOURCE/." "$TARGET/"
    find "$TARGET" -type d -name __pycache__ -prune -exec rm -rf {} +
    if [ "$REMOTE" -eq 1 ]; then rm -rf "$SOURCE"; fi
    ok "Plugin files installed."
}

download_captae() {
    bold "==> Fetching latest Captae release metadata"
    local pattern="amd64\\.AppImage"
    [ "$OS_KEY" = "mac" ] && pattern="aarch64\\.dmg"
    local url
    url="$(curl -fsSL "$CAPTAE_RELEASE_API" | grep -Eo "https://[^\"]*$pattern" | head -n 1 || true)"
    if [ -z "$url" ]; then
        warn "Could not resolve direct asset URL. Download manually: $CAPTAE_RELEASE_URL"
        if command -v open >/dev/null 2>&1; then open "$CAPTAE_RELEASE_URL" || true; fi
        return
    fi
    local dest="$HOME/Downloads/$(basename "$url")"
    mkdir -p "$HOME/Downloads"
    curl -fL "$url" -o "$dest"
    if [ "$OS_KEY" = "mac" ] && command -v open >/dev/null 2>&1; then
        open "$dest"
    else
        chmod +x "$dest" || true
    fi
}

start_web_wizard() {
    local html="$ROOT/一键安装.html"
    if [ ! -f "$html" ] || ! command -v python3 >/dev/null 2>&1; then
        return 1
    fi
    local script_self="$ROOT/install.sh"
    python3 - "$html" "$script_self" <<'PY'
import http.server, json, os, secrets, subprocess, sys, threading, webbrowser

html_path, script_path = sys.argv[1], sys.argv[2]
token = secrets.token_hex(16)

def get_status():
    out = subprocess.check_output(["bash", script_path, "--check-json"], text=True).strip()
    return json.loads(out)

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def _send(self, code, ctype, body):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", f"{ctype}; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if self.path == "/":
            html = open(html_path, "r", encoding="utf-8").read()
            boot = f"<script>window.__MRDS_BOOTSTRAP__={json.dumps({'token': token, 'status': get_status()})};</script>\n</head>"
            self._send(200, "text/html", html.replace("</head>", boot, 1))
            return
        if self.path == "/api/status":
            if self.headers.get("X-Mrds-Token") != token:
                self._send(403, "application/json", '{"ok":false}')
                return
            self._send(200, "application/json", json.dumps({"ok": True, "status": get_status()}))
            return
        self._send(404, "text/plain", "Not Found")
    def do_POST(self):
        if self.headers.get("X-Mrds-Token") != token:
            self._send(403, "application/json", '{"ok":false}')
            return
        if self.path == "/api/run":
            n = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            action = payload.get("action", "auto")
            proc = subprocess.run(["bash", script_path, "--action", action], capture_output=True, text=True)
            logs = [line for line in (proc.stdout + "\n" + proc.stderr).splitlines() if line.strip()]
            self._send(200, "application/json", json.dumps({"ok": proc.returncode == 0, "logs": logs, "status": get_status()}))
            return
        if self.path == "/api/shutdown":
            self._send(200, "application/json", '{"ok":true}')
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        self._send(404, "text/plain", "Not Found")

srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
url = f"http://127.0.0.1:{srv.server_address[1]}/"
print(f"==> Local auto-check server running at {url}")
webbrowser.open(url)
srv.serve_forever()
PY
    return 0
}

run_action() {
    local act="$1"
    case "$act" in
        uninstall)
            if [ -d "$PACKAGE_DIR" ]; then rm -rf "$PACKAGE_DIR"; ok "Removed $PACKAGE_DIR"; else warn "Nothing to remove: $PACKAGE_DIR does not exist"; fi
            return 0
            ;;
        captae-and-plugin)
            [ -z "$CAPTAE_FOUND" ] && download_captae
            ;;
    esac

    install_plugin_files
    [ "$SKIP_VERIFY" -eq 1 ] && { ok "Verification skipped."; return 0; }

    local status=0
    if [ "$act" = "captae-and-plugin" ] || [ "$act" = "captae-plugin" ] || [ "$act" = "all-shared" ] || [ "$act" = "auto" ]; then
        if [ -n "$CAPTAE_FOUND" ]; then
            bold "==> Verifying through Captae: $CAPTAE_FOUND"
            output="$("$CAPTAE_FOUND" probe "$PROBE_URL" --json 2>&1 || true)"
            if printf '%s\n' "$output" | grep -q '"site"[[:space:]]*:[[:space:]]*"Mrds66"'; then
                ok "Verified: Captae recognizes the site (Mrds66)."
            else
                warn "Plugin installed, but Captae did not confirm site recognition."
                status=1
            fi
        fi
    fi

    if [ "$act" = "ytdlp-plugin" ] || [ "$act" = "all-shared" ] || [ "$act" = "auto" ]; then
        if [ -n "$YT_DLP_FOUND" ] && { [ "$act" != "auto" ] || [ -z "$CAPTAE_FOUND" ]; }; then
            bold "==> Verifying through yt-dlp: $YT_DLP_FOUND"
            output="$("$YT_DLP_FOUND" --verbose --simulate "$PROBE_URL" 2>&1 || true)"
            if printf '%s\n' "$output" | grep -q 'Mrds66IE'; then
                ok "Verified: yt-dlp loaded plugin Mrds66IE."
            else
                warn "Plugin installed, but Mrds66IE did not appear in yt-dlp output."
                status=1
            fi
        fi
    fi
    return $status
}

select_interactive_action() {
    local rec="1"
    [ -n "$CAPTAE_FOUND" ] && rec="2" || { [ -n "$YT_DLP_FOUND" ] && rec="3"; }
    echo ""
    bold "Please choose an action:"
    echo "  1) Install Captae + mrds66 plugin$( [ "$rec" = "1" ] && echo " [Recommended]" )"
    echo "  2) Install / Update Captae plugin only$( [ "$rec" = "2" ] && echo " [Recommended]" )"
    echo "  3) Install / Update standalone yt-dlp plugin$( [ "$rec" = "3" ] && echo " [Recommended]" )"
    echo "  4) Install shared plugin for both Captae & yt-dlp"
    echo "  5) Launch 一键安装.html (Auto-Check Web UI)"
    echo "  6) Uninstall mrds66 plugin"
    echo "  0) Exit"
    printf "Enter choice [default: %s]: " "$rec"
    read -r choice || choice=""
    [ -z "$choice" ] && choice="$rec"
    case "$choice" in
        1) ACTION="captae-and-plugin" ;;
        2) ACTION="captae-plugin" ;;
        3) ACTION="ytdlp-plugin" ;;
        4) ACTION="all-shared" ;;
        5) ACTION="ui" ;;
        6) ACTION="uninstall" ;;
        0) ACTION="exit" ;;
        *) ACTION="auto" ;;
    esac
}

detect_env
[ "$CHECK_JSON" -eq 1 ] && { print_json; exit 0; }
[ "$UNINSTALL" -eq 1 ] && ACTION="uninstall"
show_summary
[ "$CHECK_ONLY" -eq 1 ] && exit 0

if [ "$UI" -eq 1 ]; then
    start_web_wizard && exit 0
fi

if [ -z "$ACTION" ]; then
    if [ -t 0 ]; then select_interactive_action; else ACTION="auto"; fi
fi

[ "$ACTION" = "exit" ] && exit 0
if [ "$ACTION" = "ui" ]; then
    start_web_wizard && exit 0
    ACTION="auto"
fi

run_action "$ACTION"
