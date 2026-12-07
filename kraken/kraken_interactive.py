#!/usr/bin/env python3
"""
Kraken AI Interactive Terminal v4.6.1 "VoidSpectre"
═══════════════════════════════════════════════════

A standalone REPL that talks directly to the Kraken AI Flask server (port 8888).
NO MCP, NO Copilot, NO per-prompt billing costs.

Usage:
    python3 kraken_interactive.py                   # default: localhost:8888
    python3 kraken_interactive.py --server http://host:8888

Architecture:
    ┌──────────────────────┐       ┌──────────────────────┐
    │  THIS SCRIPT (REPL)  │──HTTP──▶ Flask server :8888  │
    │  Interactive Terminal │       │  kraken_server.py     │
    │  Zero billing cost   │◀─JSON─│  All 74+ tools       │
    └──────────────────────┘       └──────────────────────┘
"""

import argparse
import json
import os
import re
import readline
import shlex
import signal
import subprocess
import sys
import textwrap
import time
from typing import Any, Dict, List, Optional

import requests

# ═══════════════════════════════════════════════════════════════════════════════
# ANSI colors
# ═══════════════════════════════════════════════════════════════════════════════
class C:
    """ANSI color constants."""
    RST   = "\033[0m"
    BOLD  = "\033[1m"
    DIM   = "\033[2m"
    RED   = "\033[31m"
    GREEN = "\033[32m"
    YEL   = "\033[33m"
    BLUE  = "\033[34m"
    MAG   = "\033[35m"
    CYAN  = "\033[36m"
    WHITE = "\033[37m"
    BRED  = "\033[91m"
    BGRN  = "\033[92m"
    BYEL  = "\033[93m"
    BBLU  = "\033[94m"
    BMAG  = "\033[95m"
    BCYN  = "\033[96m"
    BG_DBLUE = "\033[48;5;17m"
    STEEL = "\033[38;5;103m"
    ORANGE = "\033[38;5;208m"
    LB    = "\033[38;5;75m"   # Light blue for separator bars


# ═══════════════════════════════════════════════════════════════════════════════
# Tool registry — maps short command names to API endpoints + param specs
# ═══════════════════════════════════════════════════════════════════════════════

TOOL_REGISTRY = {
    # ── Core ──
    "cmd":          {"endpoint": "api/command",          "method": "POST", "params": ["command"], "opt": ["use_cache"]},
    "health":       {"endpoint": "health",               "method": "GET",  "params": []},
    "processes":    {"endpoint": "api/processes/list",    "method": "GET",  "params": []},
    "dashboard":    {"endpoint": "api/processes/dashboard", "method": "GET", "params": []},

    # ── Network Scanning ──
    "nmap":         {"endpoint": "api/tools/nmap",        "method": "POST", "params": ["target"], "opt": ["scan_type","ports","additional_args"]},
    "nmap-adv":     {"endpoint": "api/tools/nmap-advanced","method": "POST","params": ["target"], "opt": ["scan_type","ports","timing","nse_scripts","os_detection","version_detection","aggressive","stealth","additional_args"]},
    "rustscan":     {"endpoint": "api/tools/rustscan",    "method": "POST", "params": ["target"], "opt": ["ports","ulimit","batch_size","timeout","scripts","additional_args"]},
    "masscan":      {"endpoint": "api/tools/masscan",     "method": "POST", "params": ["target"], "opt": ["ports","rate","additional_args"]},
    "autorecon":    {"endpoint": "api/tools/autorecon",   "method": "POST", "params": ["target"], "opt": ["output_dir","port_scans","service_scans","heartbeat","timeout","additional_args"]},
    "arp-scan":     {"endpoint": "api/tools/arp-scan",    "method": "POST", "params": [], "opt": ["target","interface","local_network","timeout","retry","additional_args"]},
    "nbtscan":      {"endpoint": "api/tools/nbtscan",     "method": "POST", "params": ["target"], "opt": ["verbose","timeout","additional_args"]},

    # ── SMB / AD ──
    "enum4linux":   {"endpoint": "api/tools/enum4linux-ng","method": "POST","params": ["target"], "opt": ["username","password","domain","shares","users","groups","policy","additional_args"]},
    "netexec":      {"endpoint": "api/tools/netexec",     "method": "POST", "params": ["target"], "opt": ["protocol","username","password","hash_value","module","additional_args"]},
    "smbmap":       {"endpoint": "api/tools/smbmap",      "method": "POST", "params": ["target"], "opt": ["username","password","domain","additional_args"]},

    # ── Web Scanning ──
    "nikto":        {"endpoint": "api/tools/nikto",       "method": "POST", "params": ["target"], "opt": ["additional_args"]},
    "nuclei":       {"endpoint": "api/tools/nuclei",      "method": "POST", "params": ["target"], "opt": ["severity","tags","template","additional_args"]},
    "ffuf":         {"endpoint": "api/tools/ffuf",        "method": "POST", "params": ["url"],    "opt": ["wordlist","mode","match_codes","additional_args"]},
    "feroxbuster":  {"endpoint": "api/tools/feroxbuster", "method": "POST", "params": ["url"],    "opt": ["wordlist","threads","additional_args"]},
    "sqlmap":       {"endpoint": "api/tools/sqlmap",      "method": "POST", "params": ["target"], "opt": ["additional_args"]},
    "dalfox":       {"endpoint": "api/tools/dalfox",      "method": "POST", "params": ["target"], "opt": ["additional_args"]},
    "jaeles":       {"endpoint": "api/tools/jaeles",      "method": "POST", "params": ["url"],    "opt": ["signatures","config","threads","timeout","additional_args"]},
    "katana":       {"endpoint": "api/tools/katana",      "method": "POST", "params": ["target"], "opt": ["additional_args"]},
    "httpx":        {"endpoint": "api/tools/httpx",       "method": "POST", "params": ["target"], "opt": ["additional_args"]},
    "arjun":        {"endpoint": "api/tools/arjun",       "method": "POST", "params": ["url"],    "opt": ["additional_args"]},
    "gau":          {"endpoint": "api/tools/gau",         "method": "POST", "params": ["domain"], "opt": ["providers","include_subs","blacklist","additional_args"]},
    "waybackurls":  {"endpoint": "api/tools/waybackurls", "method": "POST", "params": ["domain"], "opt": ["get_versions","no_subs","additional_args"]},

    # ── Password ──
    "hydra":        {"endpoint": "api/tools/hydra",       "method": "POST", "params": ["target","service"], "opt": ["username","username_file","password","password_file","additional_args"]},
    "john":         {"endpoint": "api/tools/john",        "method": "POST", "params": ["hash_file"], "opt": ["wordlist","format_type","additional_args"]},
    "hashcat":      {"endpoint": "api/tools/hashcat",     "method": "POST", "params": ["hash_file"], "opt": ["attack_mode","hash_type","wordlist","additional_args"]},

    # ── OSINT ──
    "amass":        {"endpoint": "api/tools/amass",       "method": "POST", "params": ["domain"], "opt": ["additional_args"]},
    "subfinder":    {"endpoint": "api/tools/subfinder",   "method": "POST", "params": ["domain"], "opt": ["additional_args"]},

    # ── Binary / RE ──
    "radare2":      {"endpoint": "api/tools/radare2",     "method": "POST", "params": ["binary"], "opt": ["commands","additional_args"]},
    "binwalk":      {"endpoint": "api/tools/binwalk",     "method": "POST", "params": ["target"], "opt": ["additional_args"]},
    "checksec":     {"endpoint": "api/tools/checksec",    "method": "POST", "params": ["binary"], "opt": []},
    "strings":      {"endpoint": "api/tools/strings",     "method": "POST", "params": ["target"], "opt": ["min_length","encoding","additional_args"]},
    "ghidra":       {"endpoint": "api/tools/ghidra",      "method": "POST", "params": ["binary"], "opt": ["additional_args"]},
    "pwntools":     {"endpoint": "api/tools/pwntools",    "method": "POST", "params": ["script"], "opt": ["additional_args"]},
    "one-gadget":   {"endpoint": "api/tools/one-gadget",  "method": "POST", "params": ["libc"],   "opt": ["additional_args"]},
    "libc-db":      {"endpoint": "api/tools/libc-database","method":"POST", "params": ["function_name","address"], "opt": ["additional_args"]},
    "gdb":          {"endpoint": "api/tools/gdb-peda",    "method": "POST", "params": [],          "opt": ["binary","commands","attach_pid","core_file","additional_args"]},
    "angr":         {"endpoint": "api/tools/angr",        "method": "POST", "params": ["binary"],  "opt": ["additional_args"]},
    "ropper":       {"endpoint": "api/tools/ropper",      "method": "POST", "params": ["binary"],  "opt": ["gadget_type","quality","arch","search_string","additional_args"]},
    "pwninit":      {"endpoint": "api/tools/pwninit",     "method": "POST", "params": ["binary"],  "opt": ["libc","ld","template_type","additional_args"]},
    "re-identify":  {"endpoint": "api/tools/re/identify", "method": "POST", "params": ["binary"]},
    "re-full":      {"endpoint": "api/tools/re/full-analysis","method":"POST","params": ["binary"]},

    # ── Forensics ──
    "volatility":   {"endpoint": "api/tools/volatility3", "method": "POST", "params": ["memory_file","plugin"], "opt": ["output_file","additional_args"]},
    "exiftool":     {"endpoint": "api/tools/exiftool",    "method": "POST", "params": ["target"], "opt": ["additional_args"]},

    # ── Cloud / IaC ──
    "trivy":        {"endpoint": "api/tools/trivy",       "method": "POST", "params": ["target"], "opt": ["additional_args"]},
    "checkov":      {"endpoint": "api/tools/checkov",     "method": "POST", "params": ["directory"], "opt": ["framework","additional_args"]},

    # ── API / Web Advanced ──
    "api-fuzz":     {"endpoint": "api/tools/api-fuzzer",  "method": "POST", "params": ["target"], "opt": ["additional_args"]},
    "graphql":      {"endpoint": "api/tools/graphql-scanner","method":"POST","params": ["endpoint"], "opt": ["introspection","query_depth","test_mutations"]},
    "jwt":          {"endpoint": "api/tools/jwt-analyzer","method": "POST", "params": ["jwt_token"], "opt": ["target_url"]},
    "browser":      {"endpoint": "api/tools/browser-agent","method":"POST","params": ["url"],      "opt": ["additional_args"]},

    # ── Metasploit ──
    "msf":          {"endpoint": "api/tools/metasploit",  "method": "POST", "params": ["module"],  "opt": ["options"]},

    # ── Intelligence ──
    "analyze":      {"endpoint": "api/intelligence/analyze-target",       "method": "POST", "params": ["target"]},
    "select-tools": {"endpoint": "api/intelligence/select-tools",         "method": "POST", "params": ["target"], "opt": ["objective"]},
    "attack-chain": {"endpoint": "api/intelligence/create-attack-chain",  "method": "POST", "params": ["target"], "opt": ["objective"]},
    "smart-scan":   {"endpoint": "api/intelligence/smart-scan",           "method": "POST", "params": ["target"], "opt": ["objective","max_tools"]},
    "tech-detect":  {"endpoint": "api/intelligence/technology-detection",  "method": "POST", "params": ["target"]},

    # ── Sessions ──
    "session-new":    {"endpoint": "api/sessions/create",    "method": "POST", "params": [], "opt": ["target","objective","metadata"]},
    "session-load":   {"endpoint": "api/sessions/load/{id}", "method": "POST", "params": ["id"]},
    "session-list":   {"endpoint": "api/sessions/list",      "method": "GET",  "params": []},
    "session-current":{"endpoint": "api/sessions/current",   "method": "GET",  "params": []},
    "session-save":   {"endpoint": "api/sessions/save",      "method": "POST", "params": []},
    "session-update": {"endpoint": "api/sessions/update",    "method": "POST", "params": [], "opt": ["current_phase","custom_data"]},
    "finding":        {"endpoint": "api/sessions/finding",   "method": "POST", "params": ["finding_type"], "opt": ["severity","title","description","evidence","cve"]},
    "context":        {"endpoint": "api/sessions/context-summary","method":"GET","params": []},
    "stats":          {"endpoint": "api/sessions/stats",     "method": "GET",  "params": []},
    "logs":           {"endpoint": "api/sessions/logs/recent","method":"GET",  "params": [], "opt": ["count"]},

    # ── Tasks ──
    "task-start":   {"endpoint": "api/sessions/task/start", "method": "POST", "params": ["task_name"], "opt": ["target","tool","metadata"]},
    "task-end":     {"endpoint": "api/sessions/task/end",   "method": "POST", "params": [], "opt": ["task_id","status","result_data","error"]},
    "task-log":     {"endpoint": "api/sessions/task/log",   "method": "POST", "params": ["message"], "opt": ["level","task_id","data"]},
    "checkpoint":   {"endpoint": "api/sessions/checkpoint", "method": "POST", "params": ["task_id","task_name"], "opt": ["current_step","total_steps","state_data"]},

    # ── Awareness ──
    "state":        {"endpoint": "api/awareness/state",              "method": "GET",  "params": []},
    "recent":       {"endpoint": "api/awareness/commands/recent",    "method": "GET",  "params": [], "opt": ["count"]},
    "insights":     {"endpoint": "api/awareness/insights",           "method": "GET",  "params": []},
    "bg-tasks":     {"endpoint": "api/awareness/background-tasks",   "method": "GET",  "params": []},
    "backtracks":   {"endpoint": "api/awareness/backtracks/pending", "method": "GET",  "params": []},
    "failed":       {"endpoint": "api/awareness/commands/failed",    "method": "GET",  "params": [], "opt": ["limit"]},
    "aw-stats":     {"endpoint": "api/awareness/statistics",         "method": "GET",  "params": []},
    "report":       {"endpoint": "api/awareness/report",             "method": "GET",  "params": []},

    # ── Memory ──
    "mem-context":  {"endpoint": "api/memory/context",      "method": "GET",  "params": []},
    "mem-refresh":  {"endpoint": "api/memory/refresh",      "method": "POST", "params": []},
    "mem-creds":    {"endpoint": "api/memory/credentials",  "method": "GET",  "params": [], "opt": ["resource","credential_type"]},
    "mem-notes":    {"endpoint": "api/memory/notes",        "method": "GET",  "params": [], "opt": ["topic"]},
    "mem-search":   {"endpoint": "api/memory/search",       "method": "POST", "params": ["query"], "opt": ["category"]},

    # ── Files ──
    "files":        {"endpoint": "api/files/list",          "method": "GET",  "params": [], "opt": ["directory"]},
    "file-create":  {"endpoint": "api/files/create",        "method": "POST", "params": ["filename","content"]},
}

# Commands that are NOT API calls — handled locally
LOCAL_COMMANDS = {"help", "exit", "quit", "clear", "cls", "tools", "history", "!"}


# ═══════════════════════════════════════════════════════════════════════════════
# HTTP Client
# ═══════════════════════════════════════════════════════════════════════════════

class KrakenDirectClient:
    """Direct HTTP client to Flask server. No MCP, no Copilot, no billing."""

    def __init__(self, server_url: str, timeout: int = 300):
        self.server_url = server_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()

    def call(self, endpoint: str, method: str = "POST",
             json_data: Optional[Dict] = None,
             params: Optional[Dict] = None) -> Dict[str, Any]:
        """Generic API call."""
        url = f"{self.server_url}/{endpoint}"
        try:
            if method.upper() == "GET":
                r = self.session.get(url, params=params or {}, timeout=self.timeout)
            else:
                r = self.session.post(url, json=json_data or {}, timeout=self.timeout)
            r.raise_for_status()
            return r.json()
        except requests.exceptions.ConnectionError:
            return {"success": False, "error": f"Connection refused → {url}. Is the server running?"}
        except requests.exceptions.Timeout:
            return {"success": False, "error": f"Request timed out after {self.timeout}s"}
        except requests.exceptions.HTTPError as e:
            return {"success": False, "error": f"HTTP {e.response.status_code}: {e.response.text[:500]}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def health(self) -> Dict[str, Any]:
        return self.call("health", method="GET")


# ═══════════════════════════════════════════════════════════════════════════════
# Result Formatter
# ═══════════════════════════════════════════════════════════════════════════════

def format_result(data: Dict[str, Any], compact: bool = False) -> str:
    """Pretty-print an API response for the terminal."""
    lines: List[str] = []
    sep = f"{C.LB}{'━' * 79}{C.RST}"

    if not data:
        return f"{C.RED}  (empty response){C.RST}"

    # Error?
    if data.get("error"):
        lines.append(f"{C.RED}  ✖ ERROR: {data['error']}{C.RST}")
        return "\n".join(lines)

    # Success flag
    success = data.get("success", True)
    icon = f"{C.BGRN}✔{C.RST}" if success else f"{C.RED}✖{C.RST}"

    # Pull out the most interesting fields
    stdout = data.get("stdout", data.get("output", ""))
    result_inner = data.get("result", {})
    if isinstance(result_inner, dict):
        stdout = stdout or result_inner.get("stdout", result_inner.get("output", ""))

    # Command ID for reference
    cmd_id = ""
    if isinstance(result_inner, dict):
        cmd_id = result_inner.get("command_id", "")
    elif isinstance(data, dict):
        cmd_id = data.get("command_id", "")

    # Execution time
    exec_time = None
    if isinstance(result_inner, dict):
        exec_time = result_inner.get("execution_time")
    if exec_time is None:
        exec_time = data.get("execution_time")

    # Header
    lines.append(sep)
    status_str = f"{C.BGRN}SUCCESS{C.RST}" if success else f"{C.RED}FAILED{C.RST}"
    header = f"  {icon} {status_str}"
    if exec_time is not None:
        header += f"  {C.DIM}({exec_time:.1f}s){C.RST}"
    if cmd_id:
        header += f"  {C.DIM}[{cmd_id}]{C.RST}"
    lines.append(header)

    # Insights
    insights = []
    if isinstance(result_inner, dict):
        insights = result_inner.get("insights", [])
    if not insights:
        insights = data.get("insights", [])
    if insights:
        lines.append(f"  {C.CYAN}📊 Insights:{C.RST}")
        for ins in insights[:5]:
            lines.append(f"     {C.DIM}• {ins}{C.RST}")

    # Main output
    if stdout and isinstance(stdout, str) and stdout.strip():
        lines.append("")
        # Truncate very long output in compact mode
        out_lines = stdout.strip().split("\n")
        if compact and len(out_lines) > 60:
            lines.extend(f"  {l}" for l in out_lines[:30])
            lines.append(f"  {C.YEL}... ({len(out_lines) - 60} lines truncated, use 'full' to see all) ...{C.RST}")
            lines.extend(f"  {l}" for l in out_lines[-30:])
        else:
            for l in out_lines:
                lines.append(f"  {l}")
    elif not stdout and not insights:
        # Show raw JSON if nothing else
        try:
            pretty = json.dumps(data, indent=2, default=str)
            for l in pretty.split("\n")[:80]:
                lines.append(f"  {C.DIM}{l}{C.RST}")
        except Exception:
            lines.append(f"  {C.DIM}{str(data)[:2000]}{C.RST}")

    lines.append(sep)
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════════
# Command Parser
# ═══════════════════════════════════════════════════════════════════════════════

def parse_user_input(raw: str) -> tuple:
    """
    Parse user input into (tool_name, params_dict).

    Supports two styles:
        1. Shorthand:   nmap 192.168.1.1 -p 22,80,443
        2. JSON:        nmap {"target": "192.168.1.1", "ports": "22,80"}
        3. Shell pass-through:  !whoami   or   cmd whoami
    """
    raw = raw.strip()
    if not raw:
        return None, {}

    # Shell pass-through
    if raw.startswith("!"):
        return "cmd", {"command": raw[1:].strip()}

    parts = raw.split(None, 1)
    tool_name = parts[0].lower()
    rest = parts[1].strip() if len(parts) > 1 else ""

    if tool_name not in TOOL_REGISTRY and tool_name not in LOCAL_COMMANDS:
        # Maybe it's a raw shell command — auto-wrap in cmd
        return "cmd", {"command": raw}

    if tool_name in LOCAL_COMMANDS:
        return tool_name, {"args": rest}

    # Special case: "cmd" wraps everything as a single command string
    if tool_name == "cmd":
        return "cmd", {"command": rest}

    # Try JSON parse first
    if rest.startswith("{"):
        try:
            params = json.loads(rest)
            return tool_name, params
        except json.JSONDecodeError:
            pass

    # Build params from positional + key=value args
    spec = TOOL_REGISTRY[tool_name]
    required = spec.get("params", [])
    optional = spec.get("opt", [])
    all_keys = required + optional

    params = {}
    # Parse with shlex to handle quoted strings
    try:
        tokens = shlex.split(rest)
    except ValueError:
        tokens = rest.split()

    positional_idx = 0
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        # key=value style
        if "=" in tok and not tok.startswith("/"):
            k, v = tok.split("=", 1)
            # Auto-convert booleans
            if v.lower() in ("true", "yes", "1"):
                v = True
            elif v.lower() in ("false", "no", "0"):
                v = False
            params[k] = v
        elif tok.startswith("--"):
            key = tok.lstrip("-").replace("-", "_")
            # Check if next token is a value
            if i + 1 < len(tokens) and not tokens[i + 1].startswith("--"):
                v = tokens[i + 1]
                if v.lower() in ("true", "yes", "1"):
                    v = True
                elif v.lower() in ("false", "no", "0"):
                    v = False
                params[key] = v
                i += 1
            else:
                params[key] = True
        elif tok.startswith("-") and len(tok) == 2 and tok[1].isalpha():
            # Short flag like -p — treat next token as value
            key = tok[1]
            # Map common short flags
            flag_map = {"p": "ports", "s": "scan_type", "t": "timing", "u": "url",
                        "w": "wordlist", "o": "output_file", "m": "mode"}
            key = flag_map.get(key, key)
            if i + 1 < len(tokens):
                params[key] = tokens[i + 1]
                i += 1
        else:
            # Positional arg
            if positional_idx < len(required):
                params[required[positional_idx]] = tok
                positional_idx += 1
            elif positional_idx < len(all_keys):
                params[all_keys[positional_idx]] = tok
                positional_idx += 1
            else:
                # Append to additional_args
                params.setdefault("additional_args", "")
                params["additional_args"] += f" {tok}"
        i += 1

    return tool_name, params


# ═══════════════════════════════════════════════════════════════════════════════
# Tab completion
# ═══════════════════════════════════════════════════════════════════════════════

class KrakenCompleter:
    """Tab-completion for tool names and parameters."""

    def __init__(self):
        self.all_commands = sorted(list(TOOL_REGISTRY.keys()) + list(LOCAL_COMMANDS))
        self.matches: List[str] = []

    def complete(self, text: str, state: int) -> Optional[str]:
        if state == 0:
            line = readline.get_line_buffer()
            parts = line.split()
            if len(parts) <= 1:
                # Complete tool name
                self.matches = [c + " " for c in self.all_commands if c.startswith(text.lower())]
            else:
                # Complete param names for the tool
                tool = parts[0].lower()
                if tool in TOOL_REGISTRY:
                    spec = TOOL_REGISTRY[tool]
                    all_params = spec.get("params", []) + spec.get("opt", [])
                    self.matches = [f"--{p} " for p in all_params if p.startswith(text.lstrip("-"))]
                else:
                    self.matches = []

        return self.matches[state] if state < len(self.matches) else None


# ═══════════════════════════════════════════════════════════════════════════════
# Banner
# ═══════════════════════════════════════════════════════════════════════════════

BANNER = f"""{C.BCYN}
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                            ║
║   {C.BOLD}{C.WHITE}Kraken AI Interactive Terminal{C.RST}{C.BCYN}                                        ║
║   {C.STEEL}v4.6.1 "VoidSpectre"{C.BCYN}                                                    ║
║                                                                            ║
║   {C.BGRN}▶ Direct API mode — ZERO billing costs per command{C.BCYN}                    ║
║   {C.DIM}  Talks to Flask server at localhost:8888, bypasses MCP/Copilot{C.RST}{C.BCYN}   ║
║                                                                            ║
║   {C.YEL}Type 'help' for commands  •  'tools' for tool list  •  'exit' to quit{C.BCYN} ║
║                                                                            ║
╚══════════════════════════════════════════════════════════════════════════════╝{C.RST}
"""

HELP_TEXT = f"""
{C.BOLD}{C.CYAN}═══ Kraken AI Interactive Terminal — Help ═══{C.RST}

{C.BOLD}USAGE:{C.RST}
  {C.BGRN}<tool>{C.RST} {C.YEL}<positional_args>{C.RST} {C.DIM}[--param value] [param=value]{C.RST}

{C.BOLD}EXAMPLES:{C.RST}
  {C.GREEN}nmap 10.10.10.1{C.RST}                        — Quick nmap scan
  {C.GREEN}nmap 10.10.10.1 -p 22,80,443{C.RST}           — Scan specific ports
  {C.GREEN}nmap 10.10.10.1 scan_type=-sC{C.RST}          — Script scan
  {C.GREEN}nuclei http://target.com severity=high{C.RST}  — High severity vuln scan
  {C.GREEN}ffuf http://target.com/FUZZ{C.RST}             — Directory fuzzing
  {C.GREEN}cmd whoami{C.RST}                              — Run any shell command
  {C.GREEN}!ls -la /tmp{C.RST}                            — Shell shorthand (! prefix)
  {C.GREEN}hydra 10.10.10.1 ssh --username admin{C.RST}   — Brute force SSH

{C.BOLD}INTELLIGENCE:{C.RST}
  {C.GREEN}analyze target.com{C.RST}                      — AI target profiling
  {C.GREEN}smart-scan 10.10.10.1 objective=quick{C.RST}   — AI-optimized scan
  {C.GREEN}attack-chain 10.10.10.1{C.RST}                 — AI attack chain
  {C.GREEN}tech-detect target.com{C.RST}                  — Technology detection

{C.BOLD}SESSION & MEMORY:{C.RST}
  {C.GREEN}session-new target=10.10.10.1{C.RST}           — Start a pentest session
  {C.GREEN}session-current{C.RST}                         — Current session info
  {C.GREEN}finding vulnerability severity=high title="SQLi found"{C.RST}
  {C.GREEN}recent{C.RST}                                  — Recent commands
  {C.GREEN}state{C.RST}                                   — Full awareness state
  {C.GREEN}mem-context{C.RST}                             — Persistent memory

{C.BOLD}SPECIAL:{C.RST}
  {C.GREEN}health{C.RST}       — Server health check
  {C.GREEN}tools{C.RST}        — List all available tools
  {C.GREEN}dashboard{C.RST}    — Live process dashboard
  {C.GREEN}history{C.RST}      — Command history
  {C.GREEN}clear{C.RST}        — Clear screen
  {C.GREEN}exit{C.RST}         — Exit terminal

{C.BOLD}JSON MODE:{C.RST}
  {C.GREEN}nmap {{"target": "10.10.10.1", "ports": "22,80"}}{C.RST}

{C.DIM}Tab completion is available for tool names and parameters.{C.RST}
"""


# ═══════════════════════════════════════════════════════════════════════════════
# REPL
# ═══════════════════════════════════════════════════════════════════════════════

class InteractiveTerminal:
    """The main REPL loop."""

    def __init__(self, server_url: str, timeout: int = 300):
        self.client = KrakenDirectClient(server_url, timeout)
        self.server_url = server_url
        self.history: List[str] = []
        self.running = True

        # Readline setup
        self.completer = KrakenCompleter()
        readline.set_completer(self.completer.complete)
        readline.parse_and_bind("tab: complete")
        readline.set_completer_delims(" \t\n")

        # History file
        self.histfile = os.path.expanduser("~/.kraken_interactive_history")
        try:
            readline.read_history_file(self.histfile)
        except FileNotFoundError:
            pass

        # Handle Ctrl+C gracefully
        signal.signal(signal.SIGINT, self._handle_sigint)

    def _handle_sigint(self, sig, frame):
        """Ctrl+C just cancels current input, doesn't exit."""
        print(f"\n{C.YEL}  (Ctrl+C — type 'exit' to quit){C.RST}")
        # Raise KeyboardInterrupt to cancel readline
        raise KeyboardInterrupt

    def _save_history(self):
        try:
            readline.write_history_file(self.histfile)
        except Exception:
            pass

    def _prompt(self) -> str:
        return f"{C.BOLD}{C.BCYN}kraken{C.RST}{C.DIM}@{C.RST}{C.ORANGE}ai{C.RST} {C.BGRN}▶{C.RST} "

    def run(self):
        """Main REPL loop."""
        print(BANNER)

        # Initial health check
        print(f"{C.DIM}  Connecting to {self.server_url} ...{C.RST}", end="", flush=True)
        health = self.client.health()
        if health.get("status") == "healthy":
            ver = health.get("version", "?")
            tools_avail = health.get("total_tools_available", 0)
            tools_total = health.get("total_tools_count", 0)
            print(f"\r{C.BGRN}  ✔ Connected{C.RST} — v{ver} — {tools_avail}/{tools_total} tools available")
        else:
            err = health.get("error", "unknown error")
            print(f"\r{C.RED}  ✖ Cannot connect: {err}{C.RST}")
            print(f"{C.YEL}  Make sure the server is running: ./start.sh{C.RST}")
        print()

        while self.running:
            try:
                raw = input(self._prompt())
            except KeyboardInterrupt:
                continue
            except EOFError:
                print()
                break

            raw = raw.strip()
            if not raw:
                continue

            self.history.append(raw)
            self._dispatch(raw)

        self._save_history()
        print(f"\n{C.CYAN}  👋 Goodbye.{C.RST}\n")

    def _dispatch(self, raw: str):
        """Route a command to the right handler."""
        tool_name, params = parse_user_input(raw)

        if tool_name is None:
            return

        # ── Local commands ──
        if tool_name == "help":
            print(HELP_TEXT)
            return
        if tool_name in ("exit", "quit"):
            self.running = False
            return
        if tool_name in ("clear", "cls"):
            os.system("clear")
            return
        if tool_name == "tools":
            self._show_tools()
            return
        if tool_name == "history":
            self._show_history()
            return
            return

        # ── API commands ──
        if tool_name not in TOOL_REGISTRY:
            print(f"{C.RED}  Unknown command: {tool_name}{C.RST}")
            print(f"{C.DIM}  Type 'help' for available commands or prefix with '!' to run shell commands{C.RST}")
            return

        spec = TOOL_REGISTRY[tool_name]
        endpoint = spec["endpoint"]
        method = spec["method"]

        # Handle path parameters like {id}
        path_params = re.findall(r"\{(\w+)\}", endpoint)
        for pp in path_params:
            if pp in params:
                endpoint = endpoint.replace(f"{{{pp}}}", str(params.pop(pp)))
            else:
                print(f"{C.RED}  Missing required path parameter: {pp}{C.RST}")
                return

        # Validate required params
        for rp in spec.get("params", []):
            if rp in path_params:
                continue
            if rp not in params:
                print(f"{C.RED}  Missing required parameter: {rp}{C.RST}")
                all_params = spec.get("params", []) + spec.get("opt", [])
                print(f"{C.DIM}  Usage: {tool_name} {' '.join(f'<{p}>' for p in spec.get('params',[]))} {' '.join(f'[--{p}]' for p in spec.get('opt',[]))}{C.RST}")
                return

        # Execute
        t0 = time.time()
        print(f"{C.LB}{'━' * 79}{C.RST}")
        print(f"  {C.BOLD}🚀 {tool_name.upper()}{C.RST} → {C.DIM}{endpoint}{C.RST}  ", end="", flush=True)

        if method == "GET":
            result = self.client.call(endpoint, method="GET", params=params)
        else:
            result = self.client.call(endpoint, method="POST", json_data=params)

        elapsed = time.time() - t0
        print(f"{C.DIM}({elapsed:.1f}s){C.RST}")
        print(format_result(result, compact=True))
        print()

    def _show_tools(self):
        """Display categorized tool list."""
        categories = {
            "Network":      ["nmap", "nmap-adv", "rustscan", "masscan", "autorecon", "arp-scan", "nbtscan"],
            "SMB/AD":       ["enum4linux", "netexec", "smbmap"],
            "Web":          ["nikto", "nuclei", "ffuf", "feroxbuster", "sqlmap", "dalfox", "jaeles", "katana", "httpx", "arjun", "gau", "waybackurls"],
            "Password":     ["hydra", "john", "hashcat"],
            "OSINT":        ["amass", "subfinder"],
            "Binary/RE":    ["radare2", "binwalk", "checksec", "strings", "ghidra", "pwntools", "one-gadget", "libc-db", "gdb", "angr", "ropper", "pwninit", "re-identify", "re-full"],
            "Forensics":    ["volatility", "exiftool"],
            "Cloud/IaC":    ["trivy", "checkov"],
            "API/Advanced": ["api-fuzz", "graphql", "jwt", "browser"],
            "Exploit":      ["msf"],
            "Intelligence": ["analyze", "select-tools", "attack-chain", "smart-scan", "tech-detect"],
            "Session":      ["session-new", "session-load", "session-list", "session-current", "session-save", "session-update", "finding", "context", "stats", "logs"],
            "Tasks":        ["task-start", "task-end", "task-log", "checkpoint"],
            "Awareness":    ["state", "recent", "insights", "bg-tasks", "backtracks", "failed", "aw-stats", "report"],
            "Memory":       ["mem-context", "mem-refresh", "mem-creds", "mem-notes", "mem-search"],
            "Core":         ["cmd", "health", "processes", "dashboard", "files", "file-create"],
        }

        print(f"\n{C.BOLD}{C.CYAN}═══ Available Tools ({len(TOOL_REGISTRY)}) ═══{C.RST}\n")
        for cat, tools in categories.items():
            tool_str = f"{C.DIM}, {C.RST}".join(f"{C.BGRN}{t}{C.RST}" for t in tools if t in TOOL_REGISTRY)
            print(f"  {C.BOLD}{C.WHITE}{cat:15s}{C.RST}  {tool_str}")
        print(f"\n{C.DIM}  Type '<tool> --help' or 'help' for usage examples.{C.RST}\n")

    def _show_history(self):
        """Show command history."""
        print(f"\n{C.BOLD}{C.CYAN}═══ Command History ═══{C.RST}")
        start = max(0, len(self.history) - 30)
        for i, cmd in enumerate(self.history[start:], start + 1):
            print(f"  {C.DIM}{i:4d}{C.RST}  {cmd}")
        print()


# ═══════════════════════════════════════════════════════════════════════════════
# Entry point
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="Kraken AI Interactive Terminal — Direct API, zero billing costs",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            Examples:
              python3 kraken_interactive.py
              python3 kraken_interactive.py --server http://192.168.1.5:8888
              python3 kraken_interactive.py --timeout 600
        """)
    )
    parser.add_argument("--server", default="http://127.0.0.1:8888",
                        help="Kraken AI server URL (default: http://127.0.0.1:8888)")
    parser.add_argument("--timeout", type=int, default=300,
                        help="Request timeout in seconds (default: 300)")

    args = parser.parse_args()


    terminal = InteractiveTerminal(args.server, args.timeout)
    terminal.run()


if __name__ == "__main__":
    main()
