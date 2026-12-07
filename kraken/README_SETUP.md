# Kraken AI — Setup Guide

> Complete guide to set up Kraken AI ContextGuard from scratch on any system.

---

## 📋 Prerequisites

- **OS**: Kali Linux (recommended) or any Debian-based Linux
- **Python**: 3.11 or higher
- **VS Code**: With GitHub Copilot extension installed and active subscription
- **Tools**: Common pentest tools (nmap, nuclei, ffuf, etc.) — optional but recommended

---

## 🚀 Installation

### 1. Clone / Copy the Project

```bash
# Clone to any directory you prefer
git clone <your-repo-url> kraken
cd kraken
```

> **Note**: The project can live anywhere on your system. All paths are auto-detected at runtime.

### 2. Create Python Virtual Environment

```bash
python3 -m venv kraken-testingvenv
source kraken-testingvenv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Verify Installation

```bash
source kraken-testingvenv/bin/activate
python3 -c "import flask, mcp; print('Dependencies OK')"
```

---

## ⚙️ Configuration

### VS Code Copilot Integration (Automatic)

The server **automatically** installs the Copilot instructions file on startup. No manual configuration needed!

When `kraken_server.py` starts, it:
1. Copies `.github/copilot-instructions.md` → `~/.github/copilot-instructions.md`
2. Creates/updates `~/.vscode/settings.json` to point Copilot at the instructions
3. Copilot Chat will auto-enter **Terminal Bridge Mode** on every new conversation

The auto-install handles `sudo` correctly — if you run the server with `sudo`, it installs to the **original user's** home directory, not root's.

> **Manual override**: If you want to customize the instructions, edit
> `~/.github/copilot-instructions.md` directly. The server won't overwrite
> a file that's newer than the project's source copy.

### MCP Tools Configuration

Edit `kraken-ai-mcp.json` (or your VS Code MCP config) and update paths to match your install:

```json
{
  "mcpServers": {
    "kraken-ai": {
      "command": "/absolute/path/to/kraken/kraken-testingvenv/bin/python3",
      "args": ["/absolute/path/to/kraken/kraken_mcp.py"]
    }
  }
}
```

Replace `/absolute/path/to/` with the actual path where you cloned the project.

### Telegram Notifications (Optional)

Get notified on Telegram when the AI is waiting for your next prompt:

1. **Create a Telegram bot**:
   - Message [@BotFather](https://t.me/BotFather) on Telegram
   - Send `/newbot` and follow the prompts
   - Copy the **bot token** (looks like `123456:ABCdef...`)

2. **Get your chat ID**:
   - Add the bot to a group or send it a message
   - Visit `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates`
   - Find your `chat_id` in the response

3. **Store in memory** (via terminal.sh after setup):
   ```
   kraken> store note: telegram bot_token=YOUR_BOT_TOKEN chat_id=YOUR_CHAT_ID
   ```

4. **Control notifications** in terminal.sh:
   ```
   kraken> telegram-on     # Enable notifications
   kraken> telegram-off    # Disable notifications
   ```

---

## 🏃 Running the Server

### Option A: Direct Start (Recommended for first run)

```bash
cd /path/to/kraken
source kraken-testingvenv/bin/activate

# Start the server (root recommended for tools like nmap)
sudo python3 kraken_server.py
```

The server starts on `http://127.0.0.1:8888` by default.

### Option B: Create a Startup Script

Create a script anywhere on your system:

```bash
#!/bin/bash
# startkraken.sh — Kraken AI launcher
PROJECT_DIR="/path/to/kraken"  # ← Change this

if [ "$EUID" -ne 0 ]; then
    echo "ERROR: Run as root: sudo $0"
    exit 1
fi

source "$PROJECT_DIR/kraken-testingvenv/bin/activate"
python3 "$PROJECT_DIR/kraken_server.py"
```

```bash
chmod +x startkraken.sh
sudo ./startkraken.sh
```

### Option C: Using start.sh

```bash
cd /path/to/kraken
./start.sh        # Uses port 8888 by default
./start.sh 9999   # Custom port
```

### Environment Variables

| Variable | Default | Description |
|---|---|---|
| `KRAKEN_HOST` | `127.0.0.1` | Bind address (`0.0.0.0` for all interfaces) |
| `KRAKEN_PORT` | `8888` | Server port |

---

## 💬 Using Terminal Bridge Mode

### How It Works

```
┌─────────────────┐     ┌──────────────┐     ┌────────────────────┐
│  terminal.sh    │────▶│  Flask API   │────▶│  VS Code Copilot   │
│  (your prompts) │     │  (queue)     │     │  (AI processing)   │
└─────────────────┘     └──────────────┘     └────────────────────┘
   INPUT ONLY            Port 8888          Results shown in VS Code
```

**One Copilot chat turn = unlimited terminal prompts = zero extra billing.**

All results (tables, code blocks, analysis) are displayed in **VS Code Copilot Chat**. The terminal is input-only.

### Step-by-Step

1. **Start the server** (see above)

2. **Open VS Code** → Start a new **Copilot Chat** (Ctrl+L)
   - It automatically enters Terminal Bridge Mode
   - You'll see: *"🔗 Entering Terminal Bridge Mode..."*

3. **Open a separate terminal** and run:
   ```bash
   cd /path/to/kraken
   ./terminal.sh
   ```

4. **Type prompts** in `terminal.sh`:
   ```
   kraken> nmap scan 10.10.10.1
   kraken> nuclei scan https://example.com
   kraken> check memory for stored credentials
   ```

5. **View results in VS Code** Copilot Chat — full tables, code blocks, detailed analysis

6. **Type `exit`** in terminal.sh when done

### ⚠️ New Chat vs Existing Chat

The Copilot instructions **only auto-load when you start a NEW chat**. They are injected once at the beginning of a conversation and do not reload mid-conversation.

| Scenario | Auto Terminal Bridge? | What to Do |
|---|---|---|
| **New chat** (Ctrl+L) | ✅ Yes — automatic | Just start the chat, it enters bridge mode |
| **New chat with a task** | ✅ Yes — processes task first, then enters bridge mode | Type your task, it runs it, then waits for terminal |
| **Existing/ongoing chat** | ❌ No — instructions not reloaded | See workarounds below |

**Workarounds for existing chats:**

1. **Manually trigger it** — Type in the VS Code chat:
   ```
   Enter terminal bridge mode
   ```
   The AI will recognize this and start calling `terminal_wait_for_prompt`.

2. **Start a new chat** — Press **Ctrl+L** (or click the `+` button) to start a fresh Copilot Chat. The instructions will auto-load and Terminal Bridge Mode will activate automatically.

> **Recommendation**: Always start a **new chat** (Ctrl+L) when you want Terminal Bridge Mode. It's the most reliable approach and costs nothing extra.

### Terminal Commands

| Command | Action |
|---|---|
| `exit` | End session |
| `telegram-on` | Enable Telegram notifications |
| `telegram-off` | Disable Telegram notifications |
| Any text | Sent as prompt to Copilot |

---

## 🗂️ Project Structure

```
kraken/
├── kraken_server.py          # Main Flask server (port 8888)
├── kraken_mcp.py             # MCP tools (124 tools)
├── terminal.sh              # Terminal client (input only)
├── start.sh                 # Alt startup script
├── requirements.txt         # Python dependencies
├── kraken-ai-mcp.json        # MCP config template
├── .github/
│   └── copilot-instructions.md  # Auto-installed to ~/.github/
├── api/                     # Flask blueprints & routes
│   ├── routes/
│   ├── memory_routes.py
│   └── awareness_routes.py
├── core/                    # Core modules
│   ├── advanced_cache.py
│   ├── error_handler.py
│   ├── persistent_memory.py
│   ├── telemetry.py
│   └── visual.py
├── tools/                   # Security tool wrappers
├── memory/                  # Persistent storage (credentials, notes)
├── awareness/               # Command tracking data
├── sessions/                # Session checkpoints & logs
├── kraken-testingvenv/       # Python virtual environment
└── tests/                   # Test suite (1024 tests)
```

---

## 🔧 Troubleshooting

### Server won't start
```bash
# Check if port 8888 is in use
lsof -i :8888
# Kill existing process
kill $(lsof -ti:8888)
```

### Copilot doesn't enter Terminal Bridge Mode

**In a new chat:**
```bash
# Verify the instructions file exists
cat ~/.github/copilot-instructions.md

# Verify VS Code settings reference the instructions
cat ~/.vscode/settings.json

# Restart VS Code and open a new chat (Ctrl+L)
```

**In an existing chat:**
Copilot instructions only load at the start of a new conversation. They won't activate in an already-running chat. Either:
- Type `Enter terminal bridge mode` in the VS Code chat manually
- Press **Ctrl+L** to start a fresh chat (recommended)

### terminal.sh says "Connection refused"
```bash
# Make sure the server is running
curl http://127.0.0.1:8888/health
```

### Venv issues
```bash
# If the venv is broken, recreate it
rm -rf kraken-testingvenv
python3 -m venv kraken-testingvenv
source kraken-testingvenv/bin/activate
pip install -r requirements.txt
```

### Tests failing
```bash
source kraken-testingvenv/bin/activate
python3 -m pytest tests/ -v --tb=short
# Expected: 1024 passed
```

---

## 📊 Verification

Run these checks after setup:

```bash
# 1. Activate venv
source kraken-testingvenv/bin/activate

# 2. Run test suite
python3 -m pytest tests/ -q
# Expected: 1024 passed

# 3. Start server and check health
sudo python3 kraken_server.py &
curl http://127.0.0.1:8888/health

# 4. Verify copilot instructions installed
cat ~/.github/copilot-instructions.md | head -5
# Should show: "# Kraken AI — Copilot Instructions"

# 5. Verify VS Code settings
cat ~/.vscode/settings.json
# Should contain: "github.copilot.chat.codeGeneration.instructions"
```

---

## 📝 Notes

- The server binds to `127.0.0.1` by default. Set `KRAKEN_HOST=0.0.0.0` to expose on all interfaces.
- Memory data (credentials, requirements) is stored in `./memory/` — **back this up!**
- Only `kraken-testingvenv/` is needed as the Python virtual environment.
- If you see a `kraken_env/` directory, it's legacy and can be safely deleted.
- Copilot instructions auto-load only in **new chats**, not existing ones. Use **Ctrl+L** for a fresh start.
- All results are displayed in **VS Code Copilot Chat**. The terminal (terminal.sh) is input-only.
- The server auto-detects the project directory at runtime — you can install it anywhere.
