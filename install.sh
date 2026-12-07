#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════════════
#  Kraken AI — Linux installer (from a git checkout)
#
#    git clone https://github.com/Fr4GShoW/kraken.git && cd kraken && ./install.sh
#
#  Prefer a package? Download kraken-ai_<version>_all.deb from the Releases page:
#    sudo apt install ./kraken-ai_*.deb
#
#  Options (passed to `kraken install`):
#    -y, --yes          don't ask questions
#    --no-autostart     don't start the server at login
#    --no-clients       don't touch AI client configs
#    --only a,b         only these clients (claude-code, claude-desktop, cursor,
#                       windsurf, vscode, gemini, codex, opencode)
#    --tools            also install all missing security tools afterwards
#    --uninstall        remove everything the installer added
# ═══════════════════════════════════════════════════════════════════════════
set -euo pipefail
REPO="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"

YES=0 TOOLS=0 ARGS=()
for a in "$@"; do
    case "$a" in
        -y|--yes) YES=1; ARGS+=("$a") ;;
        --tools) TOOLS=1 ;;
        --uninstall) exec "$REPO/bin/kraken" uninstall ;;
        -h|--help) sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) ARGS+=("$a") ;;
    esac
done

[ "$(uname -s)" = "Linux" ] || { echo "On Windows run install.bat (or the KrakenAI-Setup.exe installer)."; exit 1; }
[ "$(id -u)" -ne 0 ] || { echo "Run the installer as your normal user, not root."; exit 1; }

# ── system packages ────────────────────────────────────────────────────────
missing=()
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null || missing+=(python3)
python3 -c 'import venv, ensurepip' 2>/dev/null || missing+=(python3-venv python3-pip)
python3 -c 'import tkinter' 2>/dev/null || missing+=(python3-tk)
command -v curl >/dev/null || missing+=(curl)
command -v git  >/dev/null || missing+=(git)

if [ ${#missing[@]} -gt 0 ]; then
    echo "Kraken needs these system packages: ${missing[*]}"
    if [ $YES -eq 0 ]; then read -r -p "Install them now with sudo? [Y/n] " r; [[ "$r" =~ ^[Nn] ]] && exit 1; fi
    if command -v apt-get >/dev/null; then
        sudo apt-get update -qq && sudo apt-get install -y "${missing[@]}"
    elif command -v dnf >/dev/null; then
        sudo dnf install -y python3 python3-pip python3-tkinter curl git
    elif command -v pacman >/dev/null; then
        sudo pacman -S --needed --noconfirm python python-pip tk curl git
    else
        echo "Please install: ${missing[*]}"; exit 1
    fi
fi

chmod +x "$REPO/bin/kraken" "$REPO/uninstall.sh" 2>/dev/null || true
python3 "$REPO/app/cli.py" install "${ARGS[@]}"
if [ $TOOLS -eq 1 ]; then
    "$REPO/bin/kraken" tools install --all || true
fi
