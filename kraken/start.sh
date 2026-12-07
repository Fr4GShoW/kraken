#!/bin/bash
# Kraken AI Server v8.7 "ContextGuard" Startup Script
# Kraken - Final optimized version

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${CYAN}╔══════════════════════════════════════════════════════════════╗${NC}"
echo -e "${CYAN}║       Kraken AI Server v8.7 'ContextGuard'                   ║${NC}"
echo -e "${CYAN}║               Kraken                               ║${NC}"
echo -e "${CYAN}╚══════════════════════════════════════════════════════════════╝${NC}"

# Check for virtual environment
if [ -d "kraken_env" ]; then
    echo -e "${GREEN}[✓]${NC} Using existing virtual environment"
    source kraken_env/bin/activate
elif [ -d ".venv" ]; then
    echo -e "${GREEN}[✓]${NC} Using .venv virtual environment"
    source .venv/bin/activate
else
    echo -e "${YELLOW}[!]${NC} No virtual environment found"
    echo -e "${YELLOW}    Run: python3 setup.py to create one${NC}"
fi

# Set port (default 8888)
PORT=${1:-8888}

# Check if port is in use
if lsof -Pi :$PORT -sTCP:LISTEN -t >/dev/null 2>&1; then
    echo -e "${RED}[!]${NC} Port $PORT is already in use"
    echo -e "${YELLOW}    Kill existing process: lsof -ti:$PORT | xargs kill -9${NC}"
    exit 1
fi

# Check Redis (optional)
if command -v redis-cli &>/dev/null; then
    if redis-cli ping >/dev/null 2>&1; then
        echo -e "${GREEN}[✓]${NC} Redis is running"
    else
        echo -e "${YELLOW}[!]${NC} Redis not responding - memory will use file fallback"
    fi
else
    echo -e "${YELLOW}[!]${NC} Redis not installed - memory will use file fallback"
fi

# Start server
echo -e "${GREEN}[*]${NC} Starting server on port $PORT..."
echo ""

# Run with Gunicorn for production, or Flask dev server
if command -v gunicorn &>/dev/null; then
    exec gunicorn -c gunicorn.conf.py --bind 0.0.0.0:$PORT kraken_server:app
else
    exec python3 kraken_server.py --port $PORT
fi
