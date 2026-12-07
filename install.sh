#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════════════
#  Kraken AI — Linux installer
# ═══════════════════════════════════════════════════════════════════════════
#  git clone https://github.com/<you>/kraken.git && cd kraken && ./install.sh
#
#  What it does (all per-user, no root needed except for missing apt packages):
#    1. checks python3 (>= 3.10), python3-venv and curl
#    2. creates the Python environment and installs dependencies
#    3. installs the `kraken` command in ~/.local/bin
#    4. adds a "Kraken AI" launcher to your applications menu
#    5. detects your AI tools (Claude Code/Desktop, Cursor, Windsurf, VS Code,
#       Gemini CLI, Codex CLI, OpenCode) and registers the Kraken MCP server
#       in each one, so it loads every time the tool starts
#    6. starts the API server at every login (systemd user service)
#
#  Options
#    -y, --yes            don't ask questions
#    --no-autostart       don't start the server at login
#    --no-clients         don't touch AI client configs
#    --only a,b           only these clients (claude-code, claude-desktop,
#                         cursor, windsurf, vscode, gemini, codex, opencode)
#    --uninstall          remove everything the installer added
# ═══════════════════════════════════════════════════════════════════════════

set -euo pipefail

REPO="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
KRAKEN="$REPO/bin/kraken"
BIN_DIR="$HOME/.local/bin"
APPS_DIR="$HOME/.local/share/applications"
ICON_DIR="$HOME/.local/share/icons/hicolor/256x256/apps"

YES=0 AUTOSTART=1 CLIENTS=1 ONLY=""
while [ $# -gt 0 ]; do
    case "$1" in
        -y|--yes) YES=1 ;;
        --no-autostart) AUTOSTART=0 ;;
        --no-clients) CLIENTS=0 ;;
        --only) shift; ONLY="${1:-}" ;;
        --only=*) ONLY="${1#--only=}" ;;
        --uninstall) exec bash "$KRAKEN" uninstall ;;
        -h|--help) sed -n '2,24p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "unknown option: $1 (see --help)"; exit 2 ;;
    esac
    shift
done

if [ -t 1 ]; then
    B=$'\e[1m' DIM=$'\e[2m' R=$'\e[0m' GRN=$'\e[32m' RED=$'\e[31m' YL=$'\e[33m' CYN=$'\e[36m' TEAL=$'\e[38;5;37m'
else
    B='' DIM='' R='' GRN='' RED='' YL='' CYN='' TEAL=''
fi
TOTAL=6
step() { printf '\n%s[%s/%s]%s %s%s%s\n' "$CYN" "$1" "$TOTAL" "$R" "$B" "$2" "$R"; }
ok()   { printf '  %s✔%s %s\n' "$GRN" "$R" "$*"; }
warn() { printf '  %s!%s %s\n' "$YL" "$R" "$*"; }
die()  { printf '\n%s✘ %s%s\n' "$RED" "$*" "$R" >&2; exit 1; }
ask()  { [ $YES -eq 1 ] && return 0; read -r -p "  $1 [Y/n] " a; [[ ! "$a" =~ ^[Nn] ]]; }

printf '%s%s' "$TEAL" "$B"
cat <<'EOF'

   ██╗  ██╗██████╗  █████╗ ██╗  ██╗███████╗███╗   ██╗
   ██║ ██╔╝██╔══██╗██╔══██╗██║ ██╔╝██╔════╝████╗  ██║
   █████╔╝ ██████╔╝███████║█████╔╝ █████╗  ██╔██╗ ██║
   ██╔═██╗ ██╔══██╗██╔══██║██╔═██╗ ██╔══╝  ██║╚██╗██║
   ██║  ██╗██║  ██║██║  ██║██║  ██╗███████╗██║ ╚████║
   ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚══════╝╚═╝  ╚═══╝
EOF
printf '%s   %sinstaller · %s%s\n' "$R" "$DIM" "$REPO" "$R"

[ "$(uname -s)" = "Linux" ] || die "Kraken AI supports Linux only."
[ "$(id -u)" -ne 0 ] || die "Run the installer as your normal user, not root (it installs per-user)."
[ -f "$REPO/kraken/kraken_server.py" ] || die "kraken/ folder missing — run install.sh from the repository root."

# ── 1. system requirements ─────────────────────────────────────────────────
step 1 "Checking system requirements"
missing=()
if command -v python3 >/dev/null && python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
    ok "python3 $(python3 -V | cut -d' ' -f2)"
else
    missing+=(python3)
fi
python3 -c 'import venv, ensurepip' 2>/dev/null && ok "python3-venv" || missing+=(python3-venv python3-pip)
command -v curl >/dev/null && ok "curl" || missing+=(curl)
command -v git  >/dev/null && ok "git"  || warn "git not found (only needed for 'kraken update')"

if [ ${#missing[@]} -gt 0 ]; then
    warn "missing: ${missing[*]}"
    if command -v apt-get >/dev/null && ask "Install them now with sudo apt-get?"; then
        sudo apt-get update -qq && sudo apt-get install -y "${missing[@]}" || die "apt-get install failed"
    elif command -v dnf >/dev/null && ask "Install them now with sudo dnf?"; then
        sudo dnf install -y python3 python3-pip curl || die "dnf install failed"
    elif command -v pacman >/dev/null && ask "Install them now with sudo pacman?"; then
        sudo pacman -S --needed --noconfirm python python-pip curl || die "pacman install failed"
    else
        die "install these packages and run ./install.sh again: ${missing[*]}"
    fi
fi

chmod +x "$KRAKEN" "$REPO"/kraken/*.sh "$REPO/uninstall.sh" 2>/dev/null || true

# ── 2. python environment ──────────────────────────────────────────────────
step 2 "Setting up the Python environment"
bash "$KRAKEN" setup

# ── 3. command ─────────────────────────────────────────────────────────────
step 3 "Installing the kraken command"
mkdir -p "$BIN_DIR"
for l in kraken kraken-mcp kraken-server; do
    ln -sfn "$KRAKEN" "$BIN_DIR/$l"
done
ok "$BIN_DIR/kraken"
# Remove launchers left by the old name (only our own scripts).
for old in socmd socmd-mcp socmd-mcp-server socmd-server socmd-status; do
    f="$BIN_DIR/$old"
    if [ -f "$f" ] && grep -qi 'socmd' "$f" 2>/dev/null; then rm -f "$f"; ok "removed old launcher $old"; fi
done
case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *)
        line='export PATH="$HOME/.local/bin:$PATH"'
        for rc in "$HOME/.bashrc" "$HOME/.zshrc"; do
            [ -f "$rc" ] && ! grep -qF "$line" "$rc" && printf '\n# added by Kraken AI\n%s\n' "$line" >> "$rc"
        done
        export PATH="$BIN_DIR:$PATH"
        warn "added ~/.local/bin to PATH — open a new terminal to use 'kraken'" ;;
esac

# ── 4. desktop launcher ────────────────────────────────────────────────────
step 4 "Adding Kraken AI to the applications menu"
mkdir -p "$APPS_DIR" "$ICON_DIR"
cp -f "$REPO/kraken/assets/kraken-logo.png" "$ICON_DIR/kraken.png" 2>/dev/null || true
cat > "$APPS_DIR/kraken.desktop" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Kraken AI
GenericName=AI Security Assistant
Comment=Kraken AI terminal — send prompts to your AI agent with 120+ security tools
Exec=$KRAKEN terminal
Icon=kraken
Terminal=true
Categories=Security;Development;Utility;
Keywords=security;pentest;ai;mcp;
Actions=status;start;stop;

[Desktop Action status]
Name=Status
Exec=sh -c '$KRAKEN status; printf "\\nPress Enter to close"; read _'

[Desktop Action start]
Name=Start server
Exec=$KRAKEN start

[Desktop Action stop]
Name=Stop server
Exec=$KRAKEN stop
EOF
command -v update-desktop-database >/dev/null && update-desktop-database "$APPS_DIR" 2>/dev/null || true
ok "launcher: Kraken AI"

# ── 5. AI clients ──────────────────────────────────────────────────────────
step 5 "Connecting your AI tools"
if [ $CLIENTS -eq 1 ]; then
    python3 "$REPO/installer/clients.py" detect ${ONLY:+--only "$ONLY"}
    echo
    bash "$KRAKEN" clients install ${ONLY:+--only "$ONLY"} || warn "some clients could not be configured (see above)"
else
    warn "skipped (--no-clients) — run later: kraken clients install"
fi

# ── 6. autostart + start ───────────────────────────────────────────────────
step 6 "Starting Kraken"
if [ $AUTOSTART -eq 1 ]; then
    bash "$KRAKEN" autostart on
fi
bash "$KRAKEN" start || warn "server did not start — run: kraken doctor"

printf '\n%s%s  Kraken AI is installed.%s\n\n' "$GRN" "$B" "$R"
cat <<EOF
  ${B}kraken status${R}      server + AI client overview
  ${B}kraken terminal${R}    open the prompt terminal (also in your apps menu)
  ${B}kraken doctor${R}      diagnose problems
  ${B}kraken help${R}        all commands

  ${DIM}Restart your AI tools (Claude Code, VS Code, OpenCode, …) once so they
  load the "kraken-ai" MCP server. After that it loads on every start.${R}

EOF
