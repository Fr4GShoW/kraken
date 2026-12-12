"""
VS Code setup for Kraken AI — terminal bridged mode with any chat model.

  kraken vscode setup     install VS Code (if missing), Copilot Chat, the Kraken
                          Bridge extension, and every MCP server found in your
                          other AI tools (Kraken included) into VS Code's mcp.json
  kraken vscode status    what is installed / connected
  kraken vscode bridge    open VS Code and enter bridged mode

Models: Copilot Chat's "Manage Models…" takes your own Anthropic, OpenAI and
Google Gemini API keys (stored in VS Code's secret storage). The Kraken Bridge
status-bar button ("Kraken: Add AI Provider Keys") opens that screen.
"""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import clients as cl
import core

Log = core.Log

EXT_SRC = core.REPO / "extras" / "vscode-bridge"
EXT_ID = "kraken-ai.kraken-bridge"
MARKETPLACE_EXTS = ["GitHub.copilot-chat"]
DEB_URL = "https://update.code.visualstudio.com/latest/linux-deb-x64/stable"
USER_DIR = cl.APP_CONFIG / "Code" / "User"


def code_bin() -> str | None:
    return cl.which("code", "code-insiders", "codium")


def builtin_copilot(code: str | None = None) -> bool:
    """Recent VS Code ships Copilot Chat as a built-in extension."""
    code = code or code_bin()
    if not code:
        return False
    real = Path(os.path.realpath(code))
    for base in (real.parent.parent, real.parent.parent / "share" / "code", Path("/usr/share/code"),
                 real.parent):
        if (base / "resources" / "app" / "extensions" / "copilot").is_dir():
            return True
    return False


# ── 1. VS Code itself ───────────────────────────────────────────────────────
def install_code(log: Log = print, gui: bool = False) -> bool:
    if code_bin():
        log(f"✔ VS Code found  {code_bin()}")
        return True
    if core.IS_WIN:
        if not shutil.which("winget"):
            log("✘ winget missing — install VS Code from https://code.visualstudio.com")
            return False
        return core.run(["winget", "install", "-e", "--id", "Microsoft.VisualStudioCode",
                         "--accept-package-agreements", "--accept-source-agreements"], log) == 0
    if not shutil.which("apt-get"):
        log("✘ only apt-based Linux is automated — install VS Code from https://code.visualstudio.com")
        return False
    deb = core.HOME / ".cache" / "kraken-vscode.deb"
    deb.parent.mkdir(parents=True, exist_ok=True)
    log("→ downloading VS Code (.deb)…")
    try:
        urllib.request.urlretrieve(DEB_URL, deb)
    except OSError as e:
        log(f"✘ download failed: {e}")
        return False
    cmd = ["apt-get", "install", "-y", str(deb)]
    if os.geteuid() != 0:  # type: ignore[attr-defined]
        if gui and shutil.which("pkexec"):
            cmd = ["pkexec", *cmd]
        elif shutil.which("sudo"):
            cmd = ["sudo", *cmd]
        else:
            log("✘ need root for apt-get (no sudo/pkexec)")
            return False
    log("→ " + " ".join(cmd))
    env = dict(os.environ, DEBIAN_FRONTEND="noninteractive")
    rc = core.run(cmd, log, env=env) if (gui or not os.isatty(0)) else subprocess.call(cmd, env=env)
    deb.unlink(missing_ok=True)
    if rc == 0 and code_bin():
        log("✔ VS Code installed")
        return True
    log("✘ VS Code install failed")
    return False


# ── 2. extensions ───────────────────────────────────────────────────────────
def build_vsix(dest: Path) -> Path:
    """Package extras/vscode-bridge into a .vsix (a zip) without needing vsce."""
    pkg = json.loads((EXT_SRC / "package.json").read_text(encoding="utf-8"))
    manifest = f"""<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011">
  <Metadata>
    <Identity Language="en-US" Id="{pkg['name']}" Version="{pkg['version']}" Publisher="{pkg['publisher']}"/>
    <DisplayName>{pkg['displayName']}</DisplayName>
    <Description xml:space="preserve">{pkg['description']}</Description>
    <Properties>
      <Property Id="Microsoft.VisualStudio.Code.Engine" Value="{pkg['engines']['vscode']}"/>
    </Properties>
  </Metadata>
  <Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation>
  <Dependencies/>
  <Assets>
    <Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/>
  </Assets>
</PackageManifest>"""
    types = """<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension=".json" ContentType="application/json"/>
  <Default Extension=".js" ContentType="application/javascript"/>
  <Default Extension=".md" ContentType="text/markdown"/>
  <Default Extension=".vsixmanifest" ContentType="text/xml"/>
</Types>"""
    out = dest / f"{pkg['name']}-{pkg['version']}.vsix"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", types)
        z.writestr("extension.vsixmanifest", manifest)
        for f in EXT_SRC.iterdir():
            if f.is_file():
                z.write(f, f"extension/{f.name}")
    return out


def install_extensions(log: Log = print) -> bool:
    code = code_bin()
    if not code:
        log("✘ VS Code not found")
        return False
    ok = True
    if builtin_copilot(code):
        log("✔ Copilot Chat is built into this VS Code")
    else:
        for ext in MARKETPLACE_EXTS:
            ok &= core.run([code, "--install-extension", ext], log) == 0
    with tempfile.TemporaryDirectory() as tmp:
        vsix = build_vsix(Path(tmp))
        rc = core.run([code, "--install-extension", str(vsix), "--force"], log)
        ok &= rc == 0
    log("✔ extensions installed" if ok else "! some extensions failed — see above")
    return ok


def write_settings(log: Log = print) -> None:
    """Point the bridge extension at this Kraken checkout."""
    USER_DIR.mkdir(parents=True, exist_ok=True)
    path = USER_DIR / "settings.json"
    data = cl.load_json(path)
    data["kraken.root"] = str(core.REPO)
    data["kraken.serverUrl"] = core.URL
    data.setdefault("chat.agent.enabled", True)
    data.setdefault("chat.mcp.access", "all")
    cl.save_json(path, data)
    log(f"✔ settings        {str(path).replace(str(core.HOME), '~')}")


# ── 3. MCP servers: Kraken + everything the other AI tools have ─────────────
def _collect_mcp_servers() -> dict[str, dict]:
    """Gather stdio/http MCP servers from every supported client's config."""
    found: dict[str, dict] = {}

    def take(name: str, e: dict) -> None:
        if not isinstance(e, dict) or name in found:
            return
        if e.get("url"):
            found[name] = {"type": e.get("type") if e.get("type") in ("http", "sse") else "http",
                           "url": e["url"], **({"headers": e["headers"]} if e.get("headers") else {})}
            return
        cmd = e.get("command")
        args = e.get("args", [])
        if isinstance(cmd, list):  # opencode style: command is argv
            cmd, args = cmd[0], cmd[1:]
        if not cmd:
            return
        entry = {"type": "stdio", "command": cmd, "args": args}
        env = e.get("env") or e.get("environment")
        if env:
            entry["env"] = env
        found[name] = entry

    claude = cl.load_json(cl.CLAUDE_JSON) if cl.CLAUDE_JSON.exists() else {}
    for n, e in (claude.get("mcpServers") or {}).items():
        take(n, e)
    for proj in (claude.get("projects") or {}).values():
        for n, e in ((proj or {}).get("mcpServers") or {}).items():
            take(n, e)
    for c in cl.CLIENTS:
        if c.key in ("claude-code", "vscode", "codex"):
            continue
        for path in c.files():
            if not path.exists():
                continue
            try:
                data = cl.load_json(path)
            except cl.ParseError:
                continue
            box = data.get("mcpServers") or data.get("mcp") or {}
            if isinstance(box, dict):
                for n, e in box.items():
                    take(n, e)
    return found


def sync_mcp(log: Log = print) -> int:
    USER_DIR.mkdir(parents=True, exist_ok=True)
    path = USER_DIR / "mcp.json"
    data = cl.load_json(path)
    servers = data.setdefault("servers", {})
    spec = core.mcp_spec()
    servers[core.MCP_NAME] = {"type": "stdio", **cl.std_entry(spec)}
    added = [core.MCP_NAME]
    for name, entry in _collect_mcp_servers().items():
        if name in servers or name in cl.LEGACY_NAMES:
            continue
        servers[name] = entry
        added.append(name)
    cl.save_json(path, data)
    log(f"✔ MCP servers     {', '.join(added)}  →  {str(path).replace(str(core.HOME), '~')}")
    return len(added)


# ── orchestration ───────────────────────────────────────────────────────────
def setup(log: Log = print, gui: bool = False) -> bool:
    log("• [1/4] VS Code")
    if not install_code(log, gui):
        return False
    log("• [2/4] extensions: Copilot Chat + Kraken Bridge")
    install_extensions(log)
    log("• [3/4] settings")
    write_settings(log)
    log("• [4/4] MCP servers")
    sync_mcp(log)
    log("✔ VS Code ready. Next:")
    log("   1. Open VS Code → status bar → 'Kraken Bridge' (or Ctrl+Shift+P → Kraken: Add AI Provider Keys)")
    log("   2. In Manage Models add your Anthropic, OpenAI and Google Gemini keys, pick a model")
    log("   3. Click 'Kraken Bridge' → type prompts in the Kraken Bridge terminal")
    return True


def status() -> dict:
    code = code_bin()
    exts: list[str] = []
    if code:
        try:
            exts = subprocess.run([code, "--list-extensions"], capture_output=True, text=True,
                                  timeout=30).stdout.lower().split()
        except (OSError, subprocess.TimeoutExpired):
            pass
    mcp = cl.load_json(USER_DIR / "mcp.json").get("servers", {}) if (USER_DIR / "mcp.json").exists() else {}
    return {
        "vscode": code,
        "copilot_chat": "github.copilot-chat" in exts or builtin_copilot(code),
        "bridge_extension": EXT_ID in exts,
        "mcp_servers": sorted(mcp),
    }


def open_bridge(log: Log = print) -> bool:
    code = code_bin()
    if not code:
        log("✘ VS Code not installed — run: kraken vscode setup")
        return False
    subprocess.Popen([code, "--open-url", f"vscode://{EXT_ID}/start"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    log("✔ VS Code opened — click 'Kraken Bridge' in the status bar if bridged mode did not start")
    return True
