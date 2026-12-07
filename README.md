<div align="center">

<img src="kraken/assets/kraken-logo.png" width="140" alt="Kraken AI logo">

# Kraken AI

**AI security automation for Linux, delivered as an MCP server.**
Install it once. Kraken finds the AI tools you already use and plugs 120+ security tools into them, every time they start.

![Linux](https://img.shields.io/badge/platform-Linux-0aa?style=flat-square)
![Python](https://img.shields.io/badge/python-3.10%2B-0aa?style=flat-square)
![MCP](https://img.shields.io/badge/protocol-MCP-0aa?style=flat-square)

</div>

---

## Install

```bash
git clone https://github.com/Fr4GShoW/kraken.git
cd kraken
./install.sh
```

That's all. The installer:

| Step | What happens |
|---|---|
| 1 | Checks for `python3` (3.10+), `python3-venv` and `curl`, and offers to install anything missing |
| 2 | Creates an isolated Python environment in `kraken/kraken_env/` and installs dependencies |
| 3 | Installs the `kraken` command in `~/.local/bin` |
| 4 | Adds **Kraken AI** to your applications menu |
| 5 | **Detects your AI tools** and registers the `kraken-ai` MCP server in each one |
| 6 | Starts the API server now and at every login (systemd user service) |

Then restart your AI tool once. From then on, Kraken loads automatically every time it starts.

> Don't move the folder after installing. If you do, run `./install.sh` again.

### Supported AI tools (auto-detected)

| Tool | Where Kraken registers itself |
|---|---|
| Claude Code | `claude mcp add -s user` (all projects) |
| Claude Desktop | `~/.config/Claude/claude_desktop_config.json` |
| Cursor | `~/.cursor/mcp.json` |
| Windsurf | `~/.codeium/windsurf/mcp_config.json` |
| VS Code / Insiders / VSCodium (Copilot) | `~/.config/Code/User/mcp.json` |
| Gemini CLI | `~/.gemini/settings.json` |
| Codex CLI | `~/.codex/config.toml` |
| OpenCode | `~/.config/opencode/opencode.json` |

Each file is backed up to `<file>.kraken.bak` before its first change. Other MCP servers in it are left alone, and a file that isn't valid JSON is never overwritten. Installed a new AI tool later? Run `kraken clients install`.

### Installer options

```bash
./install.sh --yes                     # no questions
./install.sh --only claude-code,vscode # only some clients
./install.sh --no-autostart            # don't start at login
./install.sh --no-clients              # don't touch AI client configs
./install.sh --uninstall               # undo everything
```

---

## Usage

```bash
kraken status              # server, autostart and AI clients at a glance
kraken doctor              # check everything and print fixes
kraken terminal            # prompt terminal (also in the apps menu)
kraken start | stop | restart
kraken logs [n]

kraken clients             # registration state per AI tool
kraken clients install     # (re)register in every detected tool
kraken clients remove      # unregister everywhere
kraken autostart on|off

kraken mcp-check           # MCP handshake + tool list smoke test
kraken update              # git pull, update deps, re-register
kraken uninstall
```

## How it works

```
 AI tool (Claude Code, VS Code, OpenCode, …)
        │  launches over stdio at startup
        ▼
 kraken_mcp_server.py ── MCP tools ──►  kraken_server.py  (Flask API, 127.0.0.1:8888)
        │                                     ▲
        └── starts the API if it is down,     │ systemd user service kraken.service
            and keeps it alive (watchdog)     │ also starts it at login
```

- The MCP server only writes MCP protocol frames to stdout, so hosts never drop the connection.
- If the API server is down when an AI tool starts, the MCP server starts it and restarts it if it crashes.
- Everything listens on `127.0.0.1` only.

### Configuration

| Variable | Default | |
|---|---|---|
| `KRAKEN_PORT` | `8888` | API port |
| `KRAKEN_HOST` | `127.0.0.1` | API bind address |
| `KRAKEN_SERVER_URL` | `http://127.0.0.1:8888` | URL the MCP server uses |
| `KRAKEN_NO_AUTOSTART` | unset | `1` = MCP server never spawns the API |

## Repository layout

```
.
├── install.sh / uninstall.sh   installer
├── bin/kraken                  the kraken command
├── installer/clients.py        AI-tool detection + MCP registration (stdlib only)
├── kraken/                     the application (API server, MCP server, tools)
├── examples/                   manual MCP config example
└── extras/terminal-bridge/     optional VS Code terminal-bridge patcher
```

## Troubleshooting

| Problem | Fix |
|---|---|
| `kraken: command not found` | Open a new terminal, or `export PATH="$HOME/.local/bin:$PATH"` |
| AI tool doesn't show the tools | Restart the tool, then check `kraken clients` |
| Port 8888 already in use | `KRAKEN_PORT=8899 kraken autostart on && kraken clients install` |
| Dependencies broken | `kraken setup` |
| Anything else | `kraken doctor` and `kraken logs 200` |

## Legal

Kraken drives offensive security tools. Use it only on systems you own or are explicitly authorized to test.
