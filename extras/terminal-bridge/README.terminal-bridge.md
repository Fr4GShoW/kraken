# Kraken AI — Interactive Terminal Bridge

> **Zero-cost unlimited prompts** for VS Code Copilot + Kraken AI Community Edition

## What Is This?

The Terminal Bridge enables **unlimited prompts** from a terminal within a **single VS Code Copilot conversation turn** — meaning you pay for **one** API call but can issue hundreds of commands. The AI processes each prompt using Kraken's 196+ security tools and displays results in VS Code Chat.

```
┌──────────────────────────┐         ┌────────────────────────┐
│  terminal.sh (Terminal)  │──POST──▶│  Kraken Server      │
│  User types prompts      │         │  /api/terminal/submit  │
└──────────────────────────┘         └────────┬───────────────┘
                                              │
                                              │ long-poll
                                              ▼
┌──────────────────────────┐         ┌────────────────────────┐
│  VS Code Copilot Chat    │◀──MCP──▶│  kraken_mcp.py      │
│  Shows ALL results       │         │  terminal_wait_for_..  │
└──────────────────────────┘         └────────────────────────┘
```

## Requirements

- **Kraken AI Community Edition** ([GitHub](https://github.com/CommonHuman-Lab/kraken-ai-community-edition))
- **Python 3.10+** with dependencies from Kraken's `requirements.txt`
- **VS Code** with GitHub Copilot (Chat enabled)
- **curl** and **python3** (for `terminal.sh`)
- **bash** (terminal.sh is a bash script)

## Quick Install

### Option 1: Automated (Recommended)

```bash
# 1. Clone or navigate to your Kraken AI project
cd /path/to/kraken-ai-community-edition

# 2. Run the installer
bash /path/to/kraken-terminal/install.sh
```

The installer will:
1. Copy `terminal_queue.py` → `api/routes/terminal_queue.py`
2. Patch `kraken_server.py` to register the terminal blueprint
3. Patch `kraken_mcp.py` to add `terminal_wait_for_prompt` MCP tool
4. Copy `terminal.sh` to project root
5. Create `.github/copilot-instructions.md`

Backups (`.bak`) are created for all modified files.

### Option 2: Manual

#### Step 1: Copy the Flask blueprint
```bash
cp terminal_queue.py /path/to/kraken/api/routes/terminal_queue.py
```

#### Step 2: Register in kraken_server.py
Add these lines after the existing `app.register_blueprint(...)` calls:

```python
# Terminal Prompt Queue — interactive terminal integration
from api.routes.terminal_queue import terminal_bp
app.register_blueprint(terminal_bp)
```

#### Step 3: Add MCP tools to kraken_mcp.py
Add the code from `mcp_terminal_patch.py` inside the `build_mcp()` function,
just before the `return mcp` line. This adds two MCP tools:
- `terminal_wait_for_prompt` — blocks until a terminal prompt arrives
- `terminal_queue_status` — checks the queue status

#### Step 4: Copy terminal.sh
```bash
cp terminal.sh /path/to/kraken/terminal.sh
chmod +x /path/to/kraken/terminal.sh
```

#### Step 5: Install Copilot instructions
```bash
mkdir -p /path/to/kraken/.github
cp copilot-instructions.md /path/to/kraken/.github/copilot-instructions.md
```

## Usage

### 1. Start the Kraken server
```bash
cd /path/to/kraken-ai-community-edition
python3 kraken_server.py
```

### 2. Open VS Code with MCP configured
Make sure your `mcp.json` or VS Code MCP settings point to `kraken_mcp.py`:
```json
{
  "mcpServers": {
    "kraken-ai": {
      "command": "python3",
      "args": ["kraken_mcp.py", "--server", "http://localhost:8888", "--profile", "full"],
      "timeout": 300
    }
  }
}
```

### 3. Start a Copilot chat
Open VS Code Copilot Chat. The AI will automatically enter Terminal Bridge Mode
(thanks to `.github/copilot-instructions.md`).

### 4. Open a second terminal and run terminal.sh
```bash
cd /path/to/kraken-ai-community-edition
./terminal.sh
```

### 5. Type prompts in terminal.sh
```
kraken@terminal > nmap -sV 10.10.10.1
  ✓ Sent [p_a1b2c3d4] — check VS Code for results

kraken@terminal > run nuclei on http://target.com
  ✓ Sent [p_e5f6g7h8] — check VS Code for results
```

Results appear in VS Code Copilot Chat — **not** in the terminal.

### Terminal Commands
| Command | Description |
|---|---|
| `exit` / `quit` | End the terminal session |
| `status` | Show queue status |
| `clear` | Clear the terminal screen |
| `help` | Show available commands |

## How It Works

1. **terminal.sh** sends prompts via HTTP POST to `/api/terminal/submit`
2. The prompt sits in a thread-safe queue on the Flask server
3. The MCP tool `terminal_wait_for_prompt` does a long-poll GET to `/api/terminal/wait`
4. When a prompt arrives, the AI processes it with its tools and displays results in VS Code
5. The AI calls `terminal_wait_for_prompt` again, creating an infinite loop
6. **One Copilot conversation turn = unlimited prompts = $0 extra cost**

## Architecture

### Files in this package

| File | Purpose |
|---|---|
| `terminal_queue.py` | Flask blueprint with 4 routes (submit, wait, status, end) |
| `terminal.sh` | Bash client — user types prompts here |
| `mcp_terminal_patch.py` | MCP tool code to add to `kraken_mcp.py` |
| `copilot-instructions.md` | Auto-loaded by VS Code to enforce terminal bridge behavior |
| `install.sh` | Automated installer that patches Kraken |
| `README.md` | This file |

### API Endpoints (added by terminal_queue.py)

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/terminal/submit` | Submit a prompt from the terminal |
| GET | `/api/terminal/wait?timeout=N` | Long-poll wait for a prompt (MCP calls this) |
| GET | `/api/terminal/status` | Check queue status |
| POST | `/api/terminal/end` | End the terminal session |

### Environment Variables

| Variable | Default | Description |
|---|---|---|
| `KRAKEN_SERVER` | `http://127.0.0.1:8888` | Server URL for terminal.sh |

## Troubleshooting

### terminal.sh says "OFFLINE"
- Make sure `python3 kraken_server.py` is running
- Check the server URL matches (default: `http://127.0.0.1:8888`)

### Prompts not being picked up
- Ensure VS Code Copilot Chat is open and the AI has called `terminal_wait_for_prompt`
- The AI should display "⏳ Waiting for new prompt in terminal..."
- Check the queue: type `status` in terminal.sh

### MCP tool not available
- Verify `kraken_mcp.py` was patched (search for `terminal_wait_for_prompt`)
- Restart VS Code or reload the MCP connection
- Check `kraken_mcp.py` syntax: `python3 -c "import py_compile; py_compile.compile('kraken_mcp.py')"`

### Server crashes on restart while AI is waiting
- This is expected — the long-poll connection drops
- The AI will detect the error and you can re-enter the loop
- **Never** restart the server from within the AI agent — it kills the MCP connection

## License

Same as Kraken AI Community Edition — see the main project's LICENSE file.
