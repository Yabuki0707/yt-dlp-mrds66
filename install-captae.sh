#!/usr/bin/env bash
# Installs the plugin for Captae's bundled download engine and verifies it through Captae.
#
#   bash ./install-captae.sh
#   bash ./install-captae.sh --uninstall
#   curl -fsSL https://raw.githubusercontent.com/Yabuki0707/yt-dlp-mrds66/main/install-captae.sh | bash
#
# The curl form works from any directory: when there is no checkout next to
# the script, the plugin files are fetched from the repository.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]:-.}")" 2>/dev/null && pwd || pwd)"
SOURCE="$ROOT/yt_dlp_plugins"
REMOTE_BASE="https://raw.githubusercontent.com/Yabuki0707/yt-dlp-mrds66/main/yt_dlp_plugins"
if [ "$(uname -s)" = "Darwin" ]; then
    CONFIG_ROOT="$HOME/Library/Application Support/yt-dlp"
else
    CONFIG_ROOT="${XDG_CONFIG_HOME:-$HOME/.config}/yt-dlp"
fi
PACKAGE_DIR="$CONFIG_ROOT/plugins/yt-dlp-mrds66"
TARGET="$PACKAGE_DIR/yt_dlp_plugins"
PROBE_URL="https://www.mrds66.com/archives/200543/"

UNINSTALL=0
SKIP_VERIFY=0
REMOTE=0
CAPTAE=""

usage() {
    cat <<'EOF'
Usage: install-captae.sh [--uninstall] [--skip-verify] [--captae PATH]
  --uninstall     Remove the installed plugin directory
  --skip-verify   Skip captae probe verification after installing
  --captae PATH   Explicit path to the captae executable
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --uninstall) UNINSTALL=1; shift ;;
        --skip-verify) SKIP_VERIFY=1; shift ;;
        --captae)
            if [ $# -lt 2 ] || [ -z "${2:-}" ]; then
                echo "Missing value for --captae" >&2
                exit 2
            fi
            CAPTAE="$2"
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

if [ "$UNINSTALL" -eq 1 ]; then
    if [ -d "$PACKAGE_DIR" ]; then
        rm -rf "$PACKAGE_DIR"
        ok "Removed $PACKAGE_DIR"
    else
        warn "Nothing to remove: $PACKAGE_DIR does not exist"
    fi
    exit 0
fi

if [ ! -f "$SOURCE/extractor/mrds66.py" ]; then
    bold "Fetching plugin files"
    REMOTE=1
    SOURCE="$(mktemp -d)"
    for file in __init__.py extractor/__init__.py extractor/mrds66.py extractor/_mrds_parser.py; do
        mkdir -p "$SOURCE/$(dirname "$file")"
        curl -fsSL "$REMOTE_BASE/$file" -o "$SOURCE/$file"
    done
fi

bold "Installing plugin for Captae"
mkdir -p "$TARGET"
find "$TARGET" -mindepth 1 -delete
cp -R "$SOURCE/." "$TARGET/"
find "$TARGET" -type d -name __pycache__ -prune -exec rm -rf {} +
if [ "$REMOTE" -eq 1 ]; then rm -rf "$SOURCE"; fi

if [ -z "$CAPTAE" ]; then
    candidates=(
        "$(command -v captae 2>/dev/null || true)"
        "/Applications/Captae.app/Contents/MacOS/captae"
        "$HOME/Applications/Captae.app/Contents/MacOS/captae"
        "/usr/lib/Captae/captae"
        "/usr/bin/captae"
        "$HOME/.local/bin/captae"
    )
    if [ -n "${LOCALAPPDATA:-}" ]; then
        candidates+=("$LOCALAPPDATA/Captae/captae.exe")
    fi
    for candidate in "${candidates[@]}"; do
        if [ -n "$candidate" ] && [ -x "$candidate" ]; then
            CAPTAE="$candidate"
            break
        fi
    done
fi

if [ -z "$CAPTAE" ]; then
    warn "Installed, but Captae was not found on this machine."
    echo "Download Captae: https://github.com/sol1560/Captae/releases/latest"
    echo "After installing Captae, verify with:"
    echo "  captae probe \"$PROBE_URL\" --json"
    exit 0
fi

if [ "$SKIP_VERIFY" -eq 1 ]; then
    ok "Installed. Verification skipped."
    exit 0
fi

bold "Verifying through Captae: $CAPTAE"
output="$("$CAPTAE" probe "$PROBE_URL" --json 2>&1 || true)"
if printf '%s\n' "$output" | grep -q '"site"[[:space:]]*:[[:space:]]*"Mrds66"'; then
    ok "Captae recognizes the site: Mrds66"
    echo "Restart Captae if it was already open, then paste a link."
    exit 0
fi

warn "Plugin installed, but Captae did not confirm site recognition."
printf '%s\n' "$output" | tail -6
exit 1
