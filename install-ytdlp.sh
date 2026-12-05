#!/usr/bin/env bash
# Installs the plugin for a standalone yt-dlp and verifies it with yt-dlp.
#
#   bash ./install-ytdlp.sh
#   bash ./install-ytdlp.sh --uninstall
#   curl -fsSL https://raw.githubusercontent.com/Yabuki0707/yt-dlp-mrds66/main/install-ytdlp.sh | bash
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

UNINSTALL=0
SKIP_VERIFY=0
REMOTE=0
YT_DLP=""

usage() {
    cat <<'EOF'
Usage: install-ytdlp.sh [--uninstall] [--skip-verify] [--yt-dlp PATH]
  --uninstall     Remove the installed plugin directory
  --skip-verify   Skip yt-dlp verification after installing
  --yt-dlp PATH   Explicit path to the yt-dlp executable
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --uninstall) UNINSTALL=1; shift ;;
        --skip-verify) SKIP_VERIFY=1; shift ;;
        --yt-dlp)
            if [ $# -lt 2 ] || [ -z "${2:-}" ]; then
                echo "Missing value for --yt-dlp" >&2
                exit 2
            fi
            YT_DLP="$2"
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

bold "Installing to $TARGET"
mkdir -p "$TARGET"
find "$TARGET" -mindepth 1 -delete
cp -R "$SOURCE/." "$TARGET/"
find "$TARGET" -type d -name __pycache__ -prune -exec rm -rf {} +
if [ "$REMOTE" -eq 1 ]; then rm -rf "$SOURCE"; fi

if [ "$SKIP_VERIFY" -eq 1 ]; then
    ok "Installed. Verification skipped."
    exit 0
fi

if [ -z "$YT_DLP" ]; then
    YT_DLP="$(command -v yt-dlp || true)"
fi

if [ -z "$YT_DLP" ]; then
    warn "Installed, but yt-dlp was not found."
    echo "Verify later with:"
    echo '  yt-dlp --verbose --simulate "https://www.mrds66.com/archives/200543/"'
    exit 0
fi

bold "Verifying with $YT_DLP"
output="$("$YT_DLP" --verbose --simulate 'https://www.mrds66.com/archives/200543/' 2>&1 || true)"
if printf '%s\n' "$output" | grep -q 'Mrds66IE'; then
    ok "Plugin loaded: Mrds66IE"
    exit 0
fi

warn "Plugin installed, but the extractor did not appear in yt-dlp output."
exit 1
