#!/bin/bash
# Kraken AI / Kraken — Terminal Bridge Installer
# ═══════════════════════════════════════════
#
# Patches the project it is run from to support the Interactive Terminal
# Bridge pattern (terminal.sh → HTTP queue → MCP tool → AI chat).
#
# Works on both layouts:
#   kraken_server.py   + kraken_mcp.py     (Kraken AI ContextGuard)  ← preferred
#   kraken_server.py + kraken_mcp.py (Kraken AI)          ← fallback
#
# Usage:
#   cd /path/to/project
#   bash /path/to/install.sh
#
# What it does:
#   1. Copies terminal_queue.py to api/routes/
#   2. Patches <server>.py to register the terminal blueprint
#   3. Patches <mcp>.py to add terminal_wait_for_prompt MCP tools
#      (delegates to ../mcp_terminal_patch.py — one implementation, not two)
#   4. Copies terminal.sh to project root
#   5. Installs .github/copilot-instructions.md

set -e

R='\e[0m' B='\e[1m' GN='\e[32m' RD='\e[31m' YL='\e[33m' CN='\e[36m'

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ── Locate the project files ──────────────────────────────────────────
SERVER_FILE=""
MCP_FILE=""

detect() {
    local pair s m
    for pair in "kraken_server.py:kraken_mcp.py" "kraken_server.py:kraken_mcp.py"; do
        s="${pair%%:*}"; m="${pair##*:}"
        if [ -f "$s" ] && [ -f "$m" ]; then
            SERVER_FILE="$s"; MCP_FILE="$m"
            return 0
        fi
    done
    return 1
}

# Works from the repo root too: fall back to the bundled project directory.
if ! detect; then
    for d in kraken*/; do
        if [ -f "$d/kraken_server.py" ] && [ -f "$d/kraken_mcp.py" ]; then
            echo -e "${YL}•${R} entering ${CN}${d%}/${R}"
            cd "$d"
            break
        fi
    done
fi
detect || true

echo ""
echo -e "${B}${CN}Terminal Bridge Installer${R}"
echo -e "${CN}═══════════════════════════════════════════${R}"
echo ""

if [ -z "$SERVER_FILE" ]; then
    echo -e "${RD}ERROR:${R} neither kraken_server.py nor kraken_server.py found."
    echo "Please run this script from your project directory:"
    echo "  cd /path/to/project"
    echo "  bash ${SCRIPT_DIR}/install.sh"
    exit 1
fi

echo -e "${B}Detected:${R} ${CN}${SERVER_FILE}${R} + ${CN}${MCP_FILE}${R}"
echo ""

# 1. Copy terminal_queue.py
echo -e "${B}[1/5]${R} Installing terminal_queue.py..."
mkdir -p api/routes
if [ -f "api/routes/terminal_queue.py" ]; then
    echo -e "  ${YL}Backup:${R} api/routes/terminal_queue.py.bak"
    cp api/routes/terminal_queue.py api/routes/terminal_queue.py.bak
fi
cp "${SCRIPT_DIR}/terminal_queue.py" api/routes/terminal_queue.py
echo -e "  ${GN}✅${R} api/routes/terminal_queue.py"

# 2. Patch the server to register the terminal blueprint
echo -e "${B}[2/5]${R} Patching ${SERVER_FILE}..."
if grep -q "terminal_queue" "$SERVER_FILE"; then
    echo -e "  ${YL}Already patched — skipping${R}"
else
    cp "$SERVER_FILE" "${SERVER_FILE}.bak"
    LAST_BP_LINE=$(grep -n "app.register_blueprint" "$SERVER_FILE" | tail -1 | cut -d: -f1)
    if [ -n "$LAST_BP_LINE" ]; then
        python3 - "$SERVER_FILE" "$LAST_BP_LINE" <<'PYEOF'
import sys
path, line_s = sys.argv[1], sys.argv[2]
with open(path) as f:
    lines = f.readlines()
patch = (
    "\n\n# Terminal Prompt Queue — interactive terminal integration\n"
    "from api.routes.terminal_queue import terminal_bp\n"
    "app.register_blueprint(terminal_bp)\n"
)
lines.insert(int(line_s), patch)
with open(path, "w") as f:
    f.writelines(lines)
PYEOF
        echo -e "  ${GN}✅${R} terminal_bp registered after line ${LAST_BP_LINE}"
    else
        echo -e "  ${RD}WARNING:${R} Could not find register_blueprint in ${SERVER_FILE}"
        echo "  Please add manually:"
        echo "    from api.routes.terminal_queue import terminal_bp"
        echo "    app.register_blueprint(terminal_bp)"
    fi
fi

# 3. Patch the MCP file with the terminal tools (shared implementation)
echo -e "${B}[3/5]${R} Patching ${MCP_FILE}..."
if grep -q "terminal_wait_for_prompt" "$MCP_FILE"; then
    echo -e "  ${YL}Already patched — skipping${R}"
else
    if python3 "${SCRIPT_DIR}/mcp_terminal_patch.py" "$MCP_FILE"; then
        echo -e "  ${GN}✅${R} terminal_wait_for_prompt + terminal_queue_status added"
    else
        echo -e "  ${RD}WARNING:${R} Could not patch ${MCP_FILE}"
        echo "  Please add the tools manually (see mcp_terminal_patch.py --print)"
    fi
fi

# 4. Copy terminal.sh
echo -e "${B}[4/5]${R} Installing terminal.sh..."
if [ "$SCRIPT_DIR" = "$(pwd)" ]; then
    echo -e "  ${YL}Already in project root — keeping it as is${R}"
else
    [ -f "terminal.sh" ] && cp terminal.sh terminal.sh.bak
    cp "${SCRIPT_DIR}/terminal.sh" terminal.sh
    echo -e "  ${GN}✅${R} terminal.sh (chmod +x)"
fi
chmod +x terminal.sh

# 5. Install copilot-instructions.md
echo -e "${B}[5/5]${R} Installing copilot-instructions.md..."
mkdir -p .github
if [ -f ".github/copilot-instructions.md" ]; then
    cp .github/copilot-instructions.md .github/copilot-instructions.md.bak
    echo -e "  ${YL}Backup:${R} .github/copilot-instructions.md.bak"
fi
cp "${SCRIPT_DIR}/copilot-instructions.md" .github/copilot-instructions.md
echo -e "  ${GN}✅${R} .github/copilot-instructions.md"

echo ""
echo -e "${CN}═══════════════════════════════════════════${R}"
echo -e "${B}${GN}Installation complete!${R}"
echo ""
echo -e "  ${B}Next steps:${R}"
echo -e "  1. Start the API server:   ${CN}kraken start${R}   (or python3 ${SERVER_FILE})"
echo -e "  2. Check it:               ${CN}kraken status${R}"
echo -e "  3. Open the terminal:      ${CN}kraken terminal${R}   (or ./terminal.sh)"
echo ""
