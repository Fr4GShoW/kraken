<div align="center">

<img src="kraken/assets/kraken-128.png" width="110" alt="Kraken AI logo">

# Kraken AI

**AI security automation for Linux and Windows, delivered as an MCP server.**
Install it once: Kraken finds the AI tools you already use, plugs 120+ security tools into them,
and gives you a control panel to run it all.

![Linux](https://img.shields.io/badge/Linux-Kali%20%7C%20Debian%20%7C%20Ubuntu-0aa?style=flat-square)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0aa?style=flat-square)
![MCP](https://img.shields.io/badge/protocol-MCP-0aa?style=flat-square)
[![CI](https://github.com/Fr4GShoW/kraken/actions/workflows/ci.yml/badge.svg)](https://github.com/Fr4GShoW/kraken/actions/workflows/ci.yml)

</div>

---

## Install

### Kali / Debian / Ubuntu: `.deb` package

Download `kraken-ai_<version>_all.deb` from **[Releases](https://github.com/Fr4GShoW/kraken/releases)**, then:

```bash
sudo apt install ./kraken-ai_*_all.deb
```

Open **Kraken AI** from the applications menu and press **Set up Kraken now**.

### Windows 10 / 11: setup `.exe`

Download `KrakenAI-Setup-<version>.exe` from **[Releases](https://github.com/Fr4GShoW/kraken/releases)** and run it.
No administrator rights are needed. If Python is missing, setup installs Python 3.12 for you.

### From source (either system)

```bash
git clone https://github.com/Fr4GShoW/kraken.git
cd kraken
./install.sh          # Linux
install.bat           # Windows (double-click)
```

Every install method does the same setup:

| | |
|---|---|
| Python environment | created and filled with the dependencies |
| AI tools | detected and connected to the `kraken-ai` MCP server, so it loads every time they start |
| Start at login | systemd user service on Linux, sign-in entry on Windows |
| Shortcuts | **Kraken AI** icon on the desktop and in the apps / Start menu, plus the `kraken` command |

Restart your AI tools once after installing.

## The control panel

Open **Kraken AI** from the desktop icon or menu, or run `kraken gui`.

| Page | What you can do |
|---|---|
| **Dashboard** | Server status, start / stop / restart, MCP self-test, first-run setup |
| **Tools** | See which security tools are installed and install missing ones with one click |
| **AI Clients** | Connect or disconnect Kraken for each AI tool |
| **Prompt** | Send a task to your AI agent through the MCP server |
| **Logs** | Live server log |
| **Settings** | Start at login, reinstall packages, uninstall, file locations |

## Security tools

Kraken drives external programs (nmap, nuclei, ffuf, sqlmap, …). `kraken tools` shows what's missing, and
`kraken tools install --all` (or **Tools → Install all missing**) installs everything available:

| | Kali / Linux | Windows |
|---|---|---|
| Go/Rust tools: nuclei, httpx, subfinder, katana, ffuf, gobuster, feroxbuster, dalfox, gau, amass, trivy, rustscan, … | apt, or the official GitHub release | official GitHub release `.exe` |
| Python tools: sqlmap, arjun, wafw00f, dirsearch, sherlock, volatility3, checkov, prowler, … | apt or pip | pip (into Kraken's environment) |
| Apps: nmap, Wireshark, Burp Suite, ZAP, ExifTool | apt | winget |
| Linux-only tools: hydra, nikto, masscan, enum4linux-ng, responder, … | apt | use Kali in WSL: `wsl --install -d kali-linux` |

Downloaded tools go into Kraken's own `toolbin` folder, which the server always has on its `PATH`.

## Supported AI tools

| Tool | Config Kraken writes (Linux · Windows) |
|---|---|
| Claude Code | `claude mcp add -s user` |
| Claude Desktop | `~/.config/Claude/…` · `%APPDATA%\Claude\claude_desktop_config.json` |
| Cursor | `~/.cursor/mcp.json` |
| Windsurf | `~/.codeium/windsurf/mcp_config.json` |
| VS Code / Insiders / VSCodium | `~/.config/Code/User/mcp.json` · `%APPDATA%\Code\User\mcp.json` |
| Gemini CLI | `~/.gemini/settings.json` |
| Codex CLI | `~/.codex/config.toml` |
| OpenCode (1.x and 2.x) | `~/.config/opencode/opencode.json` |

Each file is backed up to `<file>.kraken.bak` before the first change. Other servers in it are kept, and invalid files are never overwritten.

## Command line

```text
kraken gui                     control panel
kraken status | doctor         overview / diagnose problems
kraken start | stop | restart
kraken tools [install ...]     security tools
kraken clients [install|remove]
kraken autostart on|off
kraken mcp-check               MCP handshake test
kraken logs | terminal | update | uninstall
```

## Building the installers

```bash
sudo apt install nsis            # makensis builds the Windows .exe on Linux too
packaging/build-all.sh           # → dist/kraken-ai_<v>_all.deb + dist/KrakenAI-Setup-<v>.exe
```

Pushing a tag like `v4.6.1` builds both and publishes them as a GitHub Release.
Every push runs CI, which installs the `.deb` on Ubuntu and the `.exe` on Windows and checks that everything works.

## Layout

```
app/          cross-platform core: CLI, GUI, AI-client + tool installers
bin/          kraken (Linux) / kraken.cmd (Windows) launchers
kraken/       the application: API server, MCP server, tool integrations
packaging/    .deb and Windows .exe builders
install.*     source installers
```

## Legal

Kraken drives offensive security tools. Use it only on systems you own or are explicitly authorized to test.
