#!/bin/bash
# Kraken AI Interactive Terminal Launcher
# Direct API mode — ZERO billing costs per command

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
RED='\033[0;31m'
NC='\033[0m'

# Check for virtual environment
if [ -d "kraken_env" ]; then
    source kraken_env/bin/activate
elif [ -d ".venv" ]; then
    source .venv/bin/activate
fi

# Server URL (default or from args)
SERVER="${1:-http://127.0.0.1:8888}"

# Check if server is running
if ! curl -s "${SERVER}/health" > /dev/null 2>&1; then
    echo -e "${RED}[!]${NC} Kraken AI server not running at ${SERVER}"
    echo -e "${YELLOW}    Start it first: ./start.sh${NC}"
    echo ""
    read -p "Start server in background? [y/N] " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo -e "${GREEN}[*]${NC} Starting server in background..."
        nohup ./start.sh > /tmp/kraken_server.log 2>&1 &
        sleep 3
        if curl -s "${SERVER}/health" > /dev/null 2>&1; then
            echo -e "${GREEN}[✓]${NC} Server started successfully"
        else
            echo -e "${RED}[!]${NC} Server failed to start. Check /tmp/kraken_server.log"
            exit 1
        fi
    else
        echo -e "${YELLOW}[!]${NC} Continuing without server — commands will fail"
    fi
fi

# Launch interactive terminal
exec python3 kraken_interactive.py --server "$SERVER"
