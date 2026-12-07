"""CI test: AI-client registration against fake config files (Linux + Windows).

Runs app/clients.py in a sandboxed home directory, so real configs are never
touched. Checks: entries are added in every client's format, other servers
are kept, legacy entries are removed, invalid JSON is left untouched, and
remove cleans everything up.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
home = Path(tempfile.mkdtemp(prefix="kraken-home-"))
win = os.name == "nt"
appcfg = home / "AppData" / "Roaming" if win else home / ".config"

files = {
    "claude-desktop": appcfg / "Claude" / "claude_desktop_config.json",
    "cursor": home / ".cursor" / "mcp.json",
    "windsurf": home / ".codeium" / "windsurf" / "mcp_config.json",
    "vscode": appcfg / "Code" / "User" / "mcp.json",
    "gemini": home / ".gemini" / "settings.json",
    "codex": home / ".codex" / "config.toml",
    "opencode": home / ".config" / "opencode" / "opencode.json",
}
for p in files.values():
    p.parent.mkdir(parents=True, exist_ok=True)
files["claude-desktop"].write_text('{"mcpServers": {"socmd-ai": {"command": "old"}, "keep": {"command": "k"}}}')
files["vscode"].write_text('// comment\n{"servers": {"keep": {"type": "stdio", "command": "k"},},}\n')
files["gemini"].write_text('{"theme": "dark"}')
files["codex"].write_text('model = "x"\n\n[mcp_servers.keep]\ncommand = "k"\n')
files["opencode"].write_text('{"$schema": "https://opencode.ai/config.json"}')
files["cursor"].write_text("{broken")
broken = files["cursor"].read_text()

env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), XDG_CONFIG_HOME=str(home / ".config"),
           APPDATA=str(home / "AppData" / "Roaming"), LOCALAPPDATA=str(home / "AppData" / "Local"),
           PATH=os.path.dirname(sys.executable))
only = ",".join(files)


def run(*args):
    r = subprocess.run([sys.executable, str(REPO / "app" / "clients.py"), *args],
                       env=env, capture_output=True, text=True, encoding="utf-8")
    print(r.stdout, r.stderr)
    return r


run("install", "--only", only, "--env", "KRAKEN_SERVER_URL=http://127.0.0.1:8888",
    "--command", sys.executable, "--args", "srv.py", "--server", "http://127.0.0.1:8888")

d = json.loads(files["claude-desktop"].read_text())["mcpServers"]
assert "kraken-ai" in d and "keep" in d and "socmd-ai" not in d, d
v = json.loads(files["vscode"].read_text())["servers"]
assert v["kraken-ai"]["type"] == "stdio" and "keep" in v, v
assert "kraken-ai" in json.loads(files["windsurf"].read_text())["mcpServers"]
g = json.loads(files["gemini"].read_text())
assert g["theme"] == "dark" and "kraken-ai" in g["mcpServers"], g
t = files["codex"].read_text()
assert "[mcp_servers.kraken-ai]" in t and "[mcp_servers.keep]" in t, t
o = json.loads(files["opencode"].read_text())["mcp"]
assert "kraken-ai" in o or "kraken-ai" in o.get("servers", {}), o
assert files["cursor"].read_text() == broken, "invalid JSON must be left untouched"
assert (files["gemini"].parent / "settings.json.kraken.bak").exists(), "backup missing"

run("remove", "--only", only)
assert "kraken-ai" not in json.loads(files["claude-desktop"].read_text())["mcpServers"]
assert "kraken-ai" not in json.loads(files["vscode"].read_text())["servers"]
assert "[mcp_servers.kraken-ai]" not in files["codex"].read_text()
print("client registration tests: OK")
