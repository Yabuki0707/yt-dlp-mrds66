#!/usr/bin/env bash
# Installs the plugin for a standalone yt-dlp and verifies it with yt-dlp.
#
#   bash ./scripts/install-ytdlp.sh
#   bash ./scripts/install-ytdlp.sh --uninstall
#   bash ./scripts/install-ytdlp.sh --yt-dlp /path/to/yt-dlp

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE="$ROOT/yt_dlp_plugins"
PACKAGE_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/yt-dlp/plugins/yt-dlp-mrds66"
TARGET="$PACKAGE_DIR/yt_dlp_plugins"

UNINSTALL=0
SKIP_VERIFY=0
YT_DLP=""

while [ $# -gt 0 ]; do
    case "$1" in
        --uninstall) UNINSTALL=1; shift ;;
        --skip-verify) SKIP_VERIFY=1; shift ;;
        --yt-dlp) YT_DLP="${2:-}"; shift 2 ;;
        -h|--help)
            sed -n '2,7p' "$0" | sed 's/^# \{0,1\}//'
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

if [ ! -d "$SOURCE" ]; then
    echo "Cannot find $SOURCE. Run this script from the repository checkout." >&2
    exit 1
fi

bold "Installing to $TARGET"
mkdir -p "$TARGET"
find "$TARGET" -mindepth 1 -delete
cp -R "$SOURCE/." "$TARGET/"
find "$TARGET" -type d -name __pycache__ -prune -exec rm -rf {} +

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
