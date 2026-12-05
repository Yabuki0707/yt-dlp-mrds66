#!/usr/bin/env bash
# Installs the plugin for Captae's bundled download engine and verifies it through Captae.
#
#   bash ./scripts/install-captae.sh
#   bash ./scripts/install-captae.sh --uninstall
#   bash ./scripts/install-captae.sh --captae /path/to/captae

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE="$ROOT/yt_dlp_plugins"
PACKAGE_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/yt-dlp/plugins/yt-dlp-mrds66"
TARGET="$PACKAGE_DIR/yt_dlp_plugins"
PROBE_URL="https://www.mrds66.com/archives/200543/"

UNINSTALL=0
SKIP_VERIFY=0
CAPTAE=""

while [ $# -gt 0 ]; do
    case "$1" in
        --uninstall) UNINSTALL=1; shift ;;
        --skip-verify) SKIP_VERIFY=1; shift ;;
        --captae) CAPTAE="${2:-}"; shift 2 ;;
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

bold "Installing plugin for Captae"
mkdir -p "$TARGET"
find "$TARGET" -mindepth 1 -delete
cp -R "$SOURCE/." "$TARGET/"
find "$TARGET" -type d -name __pycache__ -prune -exec rm -rf {} +

if [ -z "$CAPTAE" ]; then
    for candidate in \
        "$(command -v captae 2>/dev/null || true)" \
        "/Applications/Captae.app/Contents/MacOS/captae" \
        "/usr/lib/Captae/captae" \
        "$LOCALAPPDATA/Captae/captae.exe"
    do
        if [ -n "$candidate" ] && [ -x "$candidate" ]; then
            CAPTAE="$candidate"
            break
        fi
    done
fi

if [ -z "$CAPTAE" ]; then
    warn "Installed, but Captae was not found in the default locations."
    echo "Verify later with:"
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
