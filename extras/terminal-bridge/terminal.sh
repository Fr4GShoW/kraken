#!/bin/bash
# Kraken AI — Interactive Terminal v7 (Fire & Forget)
# ════════════════════════════════════════════════════════
#
# This script provides a terminal interface for sending prompts to the
# Kraken AI MCP agent running in VS Code Copilot. The AI processes
# requests using 196+ security tools — all within a SINGLE conversation
# turn (zero additional API billing).
#
# Usage:
#   ./terminal.sh                          # Default (localhost:8888)
#   ./terminal.sh --bridge                 # Bridged mode: infinite wait loop
#   KRAKEN_SERVER=http://x.x.x.x:8888 ./terminal.sh  # Custom server
#
# Commands (interactive mode):
#   exit / quit      End session
#   status           Show queue status
#   wait             Wait for a prompt (long-poll /api/terminal/wait)
#   clear            Clear screen
#   help             Show commands

SERVER="${KRAKEN_SERVER:-http://127.0.0.1:8888}"

# ── Bridged mode flag ──
# ./terminal.sh --bridge   (or -b)  → infinite wait loop over the prompt queue
BRIDGE_MODE=false
for arg in "$@"; do
    case "$arg" in
        --bridge|-b) BRIDGE_MODE=true ;;
    esac
done

# Colors
R='\e[0m'  B='\e[1m'  D='\e[2m'
WH='\e[97m' GR='\e[90m' GN='\e[32m' RD='\e[31m' YL='\e[33m'
CN='\e[36m' BN='\e[96m' BG='\e[92m' OR='\e[33m' BL='\e[34m'
MG='\e[35m'

# Line drawing
hr() { printf "${GR}"; printf '%79s\n' '' | tr ' ' '─'; printf "${R}"; }

# ── Banner ──
clear
echo ""
hr
echo -e "  ${B}${RD}Hex${WH}Strike${R} ${B}${BN}AI${R} ${D}Interactive Terminal v7${R}"
echo -e "  ${D}Community Edition${R}"
hr
echo ""
echo -e "  ${BG}>${R} Type prompts here. AI processes with 196+ MCP tools."
echo -e "  ${BG}>${R} ONE Copilot turn = unlimited prompts = zero extra cost."
echo -e "  ${BG}>${R} All output goes to VS Code Copilot chat."
echo ""
echo -e "  ${D}Commands: exit  status  wait  clear  help  (--bridge to loop-wait)${R}"
echo ""

# Server check
hr
echo -en "  Server  "
if curl -sf "${SERVER}/health" > /dev/null 2>&1; then
    VER=$(curl -sf "${SERVER}/health" | python3 -c "import sys,json;print(json.load(sys.stdin).get('version','?'))" 2>/dev/null)
    TOOLS=$(curl -sf "${SERVER}/health" | python3 -c "import sys,json;print(json.load(sys.stdin).get('total_tools_available',0))" 2>/dev/null)
    echo -e "${BG}OK${R}  ${D}v${VER} - ${TOOLS} tools${R}"
else
    echo -e "${RD}OFFLINE${R} - Start the server first:"
    echo -e "  ${D}python3 kraken_server.py${R}"
    exit 1
fi
hr
echo ""

# ── Functions ──
submit_prompt() {
    local p="$1"
    local jp=$(python3 -c "import json,sys;print(json.dumps(sys.argv[1]))" "$p" 2>/dev/null)
    local r=$(curl -sf -X POST "${SERVER}/api/terminal/submit" -H "Content-Type: application/json" -d "{\"prompt\":${jp}}" 2>/dev/null)
    [ $? -ne 0 ] && { echo -e "  ${RD}Connection failed${R}"; return 1; }
    local pid=$(echo "$r" | python3 -c "import sys,json;print(json.load(sys.stdin).get('prompt_id','?'))" 2>/dev/null)
    echo -e "  ${BG}✓${R} ${D}Sent [${pid:0:12}] — check VS Code for results${R}"
    echo ""
    return 0
}

# Wait for a prompt from the AI (long-poll GET /api/terminal/wait).
# Mirrors the terminal_wait_for_prompt MCP tool.
wait_prompt() {
    local timeout="${1:-120}"
    local mt=$((timeout + 10))
    echo -e "  ${D}Waiting for prompt (timeout=${timeout}s)…${R}"
    local r=$(curl -sf --max-time "${mt}" "${SERVER}/api/terminal/wait?timeout=${timeout}" 2>/dev/null)
    if [ $? -ne 0 ]; then
        echo -e "  ${RD}Connection failed — retrying in 5s${R}"
        sleep 5
        return 1
    fi
    local status=$(echo "$r" | python3 -c "import sys,json;print(json.load(sys.stdin).get('status','error'))" 2>/dev/null)
    case "$status" in
        prompt)
            local pid=$(echo "$r" | python3 -c "import sys,json;print(json.load(sys.stdin).get('prompt_id','?'))" 2>/dev/null)
            local text=$(echo "$r" | python3 -c "import sys,json;print(json.load(sys.stdin).get('prompt',''))" 2>/dev/null)
            local rem=$(echo "$r" | python3 -c "import sys,json;print(json.load(sys.stdin).get('queue_remaining',0))" 2>/dev/null)
            if [ "$text" = "__EXIT__" ]; then
                echo -e "  ${RD}●${R} ${D}Terminal session ended (__EXIT__).${R}"
                echo -e "  ${D}Continuing to wait for new prompts…${R}"
                echo ""
                return 0
            fi
            echo -e "  ${BG}✓${R} ${D}Prompt received [${pid:0:12}] (${rem} remaining)${R}"
            echo -e "  ${WH}${text}${R}"
            echo ""
            ;;
        timeout)
            local msg=$(echo "$r" | python3 -c "import sys,json;print(json.load(sys.stdin).get('message','No prompt'))" 2>/dev/null)
            echo -e "  ${YL}⏳${R} ${D}${msg}${R}"
            echo ""
            ;;
        *)
            echo -e "  ${RD}Unexpected response${R}"
            echo -e "  ${D}$r${R}"
            echo ""
            return 1
            ;;
    esac
    return 0
}

# ── Bridged mode: infinite wait loop over the prompt queue ──
# Mirrors the terminal_wait_for_prompt MCP tool from the shell side.
# Long-polls /api/terminal/wait forever, displaying each prompt that arrives.
# Only stops on Ctrl+C (or when the server goes away).
bridge_mode() {
    local timeout="${1:-120}"
    clear
    echo ""
    hr
    echo -e "  ${B}${RD}Hex${WH}Strike${R} ${B}${BN}AI${R} ${D}Terminal Bridged Mode${R}"
    hr
    echo ""
    echo -e "  ${BG}■${R} ${D}Waiting for prompts from the queue (timeout=${timeout}s)…${R}"
    echo -e "  ${D}Press Ctrl+C to stop.${R}"
    echo ""
    while true; do
        wait_prompt "$timeout" || true
    done
}

# ── Main loop ──
if [ "$BRIDGE_MODE" = true ]; then
    bridge_mode 120
    exit 0
fi

while true; do
    echo -en "${B}${RD}hex${WH}strike${R}${GR}@${R}${B}terminal${R} ${BG}>${R} "
    read -r inp
    [ $? -ne 0 ] && { echo ""; inp="exit"; }
    inp=$(echo "$inp" | xargs)
    [ -z "$inp" ] && continue

    case "$inp" in
        exit|quit)
            echo ""
            hr
            echo -e "  ${B}Session ended${R}"
            hr
            curl -sf -X POST "${SERVER}/api/terminal/end" > /dev/null 2>&1
            echo ""
            exit 0 ;;
        status)
            hr
            curl -sf "${SERVER}/api/terminal/status" | python3 -c "
import sys,json
d=json.load(sys.stdin)
print(f'  Prompts:  {d.get(\"prompts_pending\",0)} pending')
print(f'  Active:   {d.get(\"session_active\",False)}')
" 2>/dev/null
            hr; echo ""; continue ;;
        wait)
            wait_prompt ;;
        clear) clear; continue ;;
        help)
            hr
            echo -e "  ${B}Commands${R}"
            echo -e "  exit          End session"
            echo -e "  status        Queue status"
            echo -e "  wait          Wait for a prompt (long-poll)"
            echo -e "  clear         Clear screen"
            echo -e "  help          Show this help"
            echo -e "  ${D}Flags${R}"
            echo -e "  --bridge / -b   Bridged mode: infinite wait loop over the queue"
            echo ""
            echo -e "  ${B}Examples${R}"
            echo -e "  nmap -sV 10.10.10.1"
            echo -e "  scan example.com with nuclei"
            echo -e "  enumerate subdomains of target.com"
            echo -e "  run gobuster on http://10.10.10.1"
            hr; echo ""; continue ;;
    esac

    submit_prompt "$inp"
done
