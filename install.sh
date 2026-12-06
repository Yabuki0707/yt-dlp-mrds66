#!/usr/bin/env bash
# Auto-detects macOS / Linux environment (Captae, standalone yt-dlp, mrds66 plugin),
# lets the user choose an installation plan interactively or via --action, and verifies.
#
#   bash ./install.sh
#   bash ./install.sh --check
#   bash ./install.sh --check-json
#   bash ./install.sh --action captae-and-plugin
#   bash ./install.sh --action ytdlp-plugin
#   bash ./install.sh --action uninstall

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
CHECK_ONLY=0
CHECK_JSON=0
OPEN_PAGE=0
UNINSTALL=0
SKIP_VERIFY=0
REMOTE=0
CAPTAE=""
YT_DLP=""

usage() {
    cat <<'EOF'
Usage: install.sh [--action MODE] [--check] [--check-json] [--open-page] [--uninstall] [--skip-verify]
  --action MODE   auto | captae-and-plugin | captae-plugin | ytdlp-plugin | all-shared | uninstall
  --check         Detect Captae / yt-dlp / plugin status only
  --check-json    Print compact JSON detection status
  --open-page     Open 一键安装.html with detected state
  --uninstall     Remove the installed plugin directory
  --skip-verify   Skip post-install verification
  --captae PATH   Explicit path to captae
  --yt-dlp PATH   Explicit path to yt-dlp
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --action)
            if [ $# -lt 2 ] || [ -z "${2:-}" ]; then
                echo "Missing value for --action" >&2
                exit 2
            fi
            ACTION="$2"
            shift 2
            ;;
        --check) CHECK_ONLY=1; shift ;;
        --check-json) CHECK_JSON=1; shift ;;
        --open-page) OPEN_PAGE=1; shift ;;
        --uninstall) UNINSTALL=1; shift ;;
        --skip-verify) SKIP_VERIFY=1; shift ;;
        --captae)
            CAPTAE="${2:-}"
            shift 2
            ;;
        --yt-dlp)
            YT_DLP="${2:-}"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done

bold() { printf '\033[1m%s\033[0m\n' "$*"; }
ok() { printf '\033[32m%s\033[0m\n' "$*"; }
warn() { printf '\033[33m%s\033[0m\n' "$*"; }
info() { printf '\033[36m%s\033[0m\n' "$*"; }

detect_env() {
    if [ -z "$CAPTAE" ]; then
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
                CAPTAE="$candidate"
                break
            fi
        done
    fi

    if [ -z "$YT_DLP" ]; then
        YT_DLP="$(command -v yt-dlp 2>/dev/null || true)"
    fi

    PLUGIN_INSTALLED=0
    if [ -f "$TARGET/extractor/mrds66.py" ]; then
        PLUGIN_INSTALLED=1
    fi
}

json_escape() {
    printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g'
}

print_json() {
    local c_bool="false" y_bool="false" p_bool="false"
    [ -n "$CAPTAE" ] && c_bool="true"
    [ -n "$YT_DLP" ] && y_bool="true"
    [ "$PLUGIN_INSTALLED" -eq 1 ] && p_bool="true"
    local c_esc y_esc p_esc
    c_esc="$(json_escape "$CAPTAE")"
    y_esc="$(json_escape "$YT_DLP")"
    p_esc="$(json_escape "$( [ "$PLUGIN_INSTALLED" -eq 1 ] && printf '%s' "$PACKAGE_DIR" || printf '' )")"
    local json
    json="$(printf '{"os":"%s","captaeInstalled":%s,"captaePath":"%s","ytdlpInstalled":%s,"ytdlpPath":"%s","pluginInstalled":%s,"pluginPath":"%s"}' \
        "$OS_KEY" "$c_bool" "$c_esc" "$y_bool" "$y_esc" "$p_bool" "$p_esc")"
    if command -v pbcopy >/dev/null 2>&1; then
        printf '%s' "$json" | pbcopy || true
    elif command -v wl-copy >/dev/null 2>&1; then
        printf '%s' "$json" | wl-copy || true
    elif command -v xclip >/dev/null 2>&1; then
        printf '%s' "$json" | xclip -selection clipboard || true
    fi
    printf '%s\n' "$json"
}

show_summary() {
    bold "==> Detecting local environment"
    echo "  [OS]     $OS_RAW ($(uname -m))"
    if [ -n "$CAPTAE" ]; then
        ok "  [FOUND]  Captae       : $CAPTAE"
    else
        warn "  [MISS]   Captae       : Not installed"
    fi

    if [ -n "$YT_DLP" ]; then
        ok "  [FOUND]  yt-dlp       : $YT_DLP"
    else
        warn "  [MISS]   yt-dlp       : Not found"
    fi

    if [ "$PLUGIN_INSTALLED" -eq 1 ]; then
        ok "  [FOUND]  mrds66 plugin: $PACKAGE_DIR"
    else
        warn "  [MISS]   mrds66 plugin: Not installed ($PACKAGE_DIR)"
    fi
}

open_guide_page() {
    local html="$ROOT/一键安装.html"
    if [ ! -f "$html" ]; then
        warn "Guide page not found: $html"
        return
    fi
    local c=0 y=0 p=0
    [ -n "$CAPTAE" ] && c=1
    [ -n "$YT_DLP" ] && y=1
    [ "$PLUGIN_INSTALLED" -eq 1 ] && p=1
    local url="file://$html?os=$OS_KEY&captae=$c&ytdlp=$y&plugin=$p"
    if command -v open >/dev/null 2>&1; then
        open "$url"
    elif command -v xdg-open >/dev/null 2>&1; then
        xdg-open "$url"
    else
        echo "Open in browser: $url"
    fi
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
    local pattern
    if [ "$OS_KEY" = "mac" ]; then
        pattern="aarch64\\.dmg"
    else
        pattern="amd64\\.AppImage"
    fi
    local url
    url="$(curl -fsSL "$CAPTAE_RELEASE_API" | grep -Eo "https://[^\"]*$pattern" | head -n 1 || true)"
    if [ -z "$url" ]; then
        warn "Could not resolve direct asset URL. Please download manually: $CAPTAE_RELEASE_URL"
        if command -v open >/dev/null 2>&1; then open "$CAPTAE_RELEASE_URL" || true; fi
        return
    fi
    local dest="$HOME/Downloads/$(basename "$url")"
    mkdir -p "$HOME/Downloads"
    bold "==> Downloading $(basename "$url") to $dest"
    curl -fL "$url" -o "$dest"
    if [ "$OS_KEY" = "mac" ] && command -v open >/dev/null 2>&1; then
        open "$dest"
        info "Opened DMG. Drag Captae.app into Applications, then launch it once."
    else
        chmod +x "$dest" || true
        info "Downloaded AppImage to $dest. Run it directly to launch Captae."
    fi
}

select_interactive_action() {
    local rec="1"
    if [ -n "$CAPTAE" ]; then
        rec="2"
    elif [ -n "$YT_DLP" ]; then
        rec="3"
    fi

    echo ""
    bold "Please choose an action:"
    echo "  1) Install Captae + mrds66 plugin$( [ "$rec" = "1" ] && echo " [Recommended]" )"
    echo "  2) Install / Update Captae plugin only$( [ "$rec" = "2" ] && echo " [Recommended]" )"
    echo "  3) Install / Update standalone yt-dlp plugin$( [ "$rec" = "3" ] && echo " [Recommended]" )"
    echo "  4) Install shared plugin for both Captae & yt-dlp"
    echo "  5) Open 一键安装.html with current detection state"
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
        5) ACTION="open-page" ;;
        6) ACTION="uninstall" ;;
        0) ACTION="exit" ;;
        *) ACTION="auto" ;;
    esac
}

detect_env

if [ "$CHECK_JSON" -eq 1 ]; then
    print_json
    exit 0
fi

[ "$UNINSTALL" -eq 1 ] && ACTION="uninstall"

show_summary

if [ "$OPEN_PAGE" -eq 1 ]; then
    open_guide_page
    exit 0
fi

if [ "$CHECK_ONLY" -eq 1 ]; then
    exit 0
fi

if [ -z "$ACTION" ]; then
    if [ -t 0 ]; then
        select_interactive_action
    else
        ACTION="auto"
    fi
fi

case "$ACTION" in
    exit) exit 0 ;;
    open-page) open_guide_page; exit 0 ;;
    uninstall)
        if [ -d "$PACKAGE_DIR" ]; then
            rm -rf "$PACKAGE_DIR"
            ok "Removed $PACKAGE_DIR"
        else
            warn "Nothing to remove: $PACKAGE_DIR does not exist"
        fi
        exit 0
        ;;
esac

if [ "$ACTION" = "captae-and-plugin" ] && [ -z "$CAPTAE" ]; then
    download_captae
fi

install_plugin_files

if [ "$SKIP_VERIFY" -eq 1 ]; then
    ok "Verification skipped."
    exit 0
fi

status=0
if [ "$ACTION" = "captae-and-plugin" ] || [ "$ACTION" = "captae-plugin" ] || [ "$ACTION" = "all-shared" ] || [ "$ACTION" = "auto" ]; then
    if [ -n "$CAPTAE" ]; then
        bold "==> Verifying through Captae: $CAPTAE"
        output="$("$CAPTAE" probe "$PROBE_URL" --json 2>&1 || true)"
        if printf '%s\n' "$output" | grep -q '"site"[[:space:]]*:[[:space:]]*"Mrds66"'; then
            ok "Verified: Captae recognizes the site (Mrds66)."
        else
            warn "Plugin installed, but Captae did not confirm site recognition."
            status=1
        fi
    elif [ "$ACTION" = "captae-and-plugin" ] || [ "$ACTION" = "captae-plugin" ]; then
        warn "Captae not detected yet. Download: $CAPTAE_RELEASE_URL"
    fi
fi

if [ "$ACTION" = "ytdlp-plugin" ] || [ "$ACTION" = "all-shared" ] || [ "$ACTION" = "auto" ]; then
    if [ -n "$YT_DLP" ] && { [ "$ACTION" != "auto" ] || [ -z "$CAPTAE" ]; }; then
        bold "==> Verifying through yt-dlp: $YT_DLP"
        output="$("$YT_DLP" --verbose --simulate "$PROBE_URL" 2>&1 || true)"
        if printf '%s\n' "$output" | grep -q 'Mrds66IE'; then
            ok "Verified: yt-dlp loaded plugin Mrds66IE."
        else
            warn "Plugin installed, but Mrds66IE did not appear in yt-dlp output."
            status=1
        fi
    elif [ "$ACTION" = "ytdlp-plugin" ] && [ -z "$YT_DLP" ]; then
        warn "yt-dlp not found in PATH. Install yt-dlp and the pre-installed plugin will work automatically."
    fi
fi

exit $status
