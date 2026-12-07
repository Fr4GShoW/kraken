#!/bin/bash
# Kraken AI — Interactive Terminal v7 (Fire & Forget)
# ════════════════════════════════════════════════════

SERVER="${KRAKEN_SERVER:-http://127.0.0.1:8888}"

# Telegram
TG_TOKEN="8214624546:AAH5ASdCGgA--vweNADiVqkiflRV-zTzaYI"
TG_CHAT="-5083076594"
TG_ON=true
tg() { [ "$TG_ON" = true ] && curl -sf -X POST "https://api.telegram.org/bot${TG_TOKEN}/sendMessage" -d "chat_id=${TG_CHAT}" -d "text=$1" > /dev/null 2>&1 & }

# Colors (safe for minimal terminals)
R='\e[0m'  B='\e[1m'  D='\e[2m'
WH='\e[97m' GR='\e[90m' GN='\e[32m' RD='\e[31m' YL='\e[33m'
CN='\e[36m' BN='\e[96m' BG='\e[92m' OR='\e[33m' BL='\e[34m'

# Simple line drawing
hr() { printf "${GR}"; printf '%79s\n' '' | tr ' ' '-'; printf "${R}"; }

# ── Banner ──
clear
echo ""
hr
echo -e "  ${B}${BN}Kraken AI${R} ${D}Interactive Terminal v7${R}"
echo -e "  ${D}v4.6.1 VoidSpectre${R}"
hr
echo ""
echo -e "  ${BG}>${R} Type prompts here. AI processes with 97+ MCP tools."
echo -e "  ${BG}>${R} ONE Copilot turn = unlimited prompts = zero extra cost."
echo -e "  ${BG}>${R} All output goes to VS Code Copilot chat."
echo ""
echo -e "  ${D}Commands: exit  status  clear  help  telegram-on  telegram-off${R}"
echo ""

# Server check
hr
echo -en "  Server  "
if curl -sf "${SERVER}/health" > /dev/null 2>&1; then
    VER=$(curl -sf "${SERVER}/health" | python3 -c "import sys,json;print(json.load(sys.stdin).get('version','?'))" 2>/dev/null)
    TOOLS=$(curl -sf "${SERVER}/health" | python3 -c "import sys,json;print(json.load(sys.stdin).get('total_tools_available',0))" 2>/dev/null)
    echo -e "${BG}OK${R}  ${D}v${VER} - ${TOOLS} tools${R}"
else
    echo -e "${RD}OFFLINE${R} - run ./start.sh first"
    exit 1
fi
echo -en "  Telegram  "
[ "$TG_ON" = true ] && echo -e "${BG}ON${R}" || echo -e "${YL}OFF${R}"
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

# ── Main loop ──
while true; do
    echo -en "${B}${BN}kraken${R}${GR}@${R}${B}terminal${R} ${BG}>${R} "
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
print(f'  Prompts:   {d.get(\"prompts_pending\",0)} pending')
print(f'  Responses: {d.get(\"responses_pending\",0)} pending')
print(f'  Active:    {d.get(\"session_active\",False)}')
" 2>/dev/null
            hr; echo ""; continue ;;
        clear) clear; continue ;;
        telegram-on)  TG_ON=true;  echo -e "  ${BG}Telegram ON${R}"; echo ""; continue ;;
        telegram-off) TG_ON=false; echo -e "  ${YL}Telegram OFF${R}"; echo ""; continue ;;
        help)
            hr
            echo -e "  ${B}Commands${R}"
            echo -e "  exit          End session"
            echo -e "  status        Queue status"
            echo -e "  clear         Clear screen"
            echo -e "  telegram-on   Enable alerts"
            echo -e "  telegram-off  Disable alerts"
            hr; echo ""; continue ;;
    esac

    submit_prompt "$inp"
done
