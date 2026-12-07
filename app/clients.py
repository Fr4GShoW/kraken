#!/usr/bin/env python3
"""
Kraken AI — MCP client detector & configurator
===============================================

Finds the AI coding tools installed for the current user and registers the
Kraken MCP server in each of them, so it is loaded automatically every time
that tool starts.

Supported clients
-----------------
  claude-code     Claude Code CLI        (`claude mcp add -s user`, fallback ~/.claude.json)
  claude-desktop  Claude Desktop         ~/.config/Claude/  (Windows: %APPDATA%\\Claude\\)
  cursor          Cursor                 ~/.cursor/mcp.json
  windsurf        Windsurf               ~/.codeium/windsurf/mcp_config.json
  vscode          VS Code / Insiders /   ~/.config/<Code|...>/User/mcp.json  (Windows: %APPDATA%\\Code\\User)
                  VSCodium (Copilot)
  gemini          Gemini CLI             ~/.gemini/settings.json
  codex           OpenAI Codex CLI       ~/.codex/config.toml
  opencode        OpenCode               ~/.config/opencode/opencode.json

Usage
-----
  clients.py detect                         list what is installed
  clients.py install  --command PY --args A B ...   register in every detected client
  clients.py remove   [--name NAME]         unregister from every client
  clients.py status                         show where Kraken is registered

Options: --only claude-code,vscode   restrict to some clients
         --name kraken-ai            server id (default kraken-ai)
         --dry-run                   print what would change, write nothing

Uses only the Python standard library. Every file is backed up to
<file>.kraken.bak before its first modification, and written atomically.
A config file that cannot be parsed is never overwritten.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

HOME = Path.home()
IS_WIN = os.name == "nt"
XDG_CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
# Where GUI apps (Claude Desktop, VS Code) keep settings: %APPDATA% on Windows.
APP_CONFIG = Path(os.environ.get("APPDATA", HOME / "AppData/Roaming")) if IS_WIN else XDG_CONFIG
LOCALAPPDATA = Path(os.environ.get("LOCALAPPDATA", HOME / "AppData/Local"))
DEFAULT_NAME = "kraken-ai"
LEGACY_NAMES = ("socmd-ai",)  # removed automatically when Kraken is installed

# ── pretty output ───────────────────────────────────────────────────────────
TTY = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
def _c(code: str) -> str: return f"\033[{code}m" if TTY else ""
R, B, DIM, GRN, RED, YL, CYN = _c("0"), _c("1"), _c("2"), _c("32"), _c("31"), _c("33"), _c("36")
def ok(msg):   print(f"  {GRN}✔{R} {msg}")
def warn(msg): print(f"  {YL}!{R} {msg}")
def err(msg):  print(f"  {RED}✘{R} {msg}")
def info(msg): print(f"  {CYN}•{R} {msg}")


# ── file helpers ────────────────────────────────────────────────────────────
def which(*names: str) -> str | None:
    if IS_WIN:
        extra = [APP_CONFIG / "npm", HOME / ".opencode/bin", HOME / ".local/bin", HOME / ".bun/bin",
                 LOCALAPPDATA / "Programs/cursor", LOCALAPPDATA / "Programs/Windsurf",
                 LOCALAPPDATA / "Programs/Microsoft VS Code/bin", LOCALAPPDATA / "AnthropicClaude"]
        names = tuple(n + ext for n in names for ext in (".exe", ".cmd", ""))
    else:
        extra = [HOME / ".local/bin", HOME / ".opencode/bin", HOME / ".npm-global/bin",
                 HOME / ".bun/bin", Path("/usr/local/bin"), Path("/snap/bin")]
    for n in names:
        p = shutil.which(n)
        if p:
            return p
        for d in extra:
            if (d / n).exists():
                return str(d / n)
    return None


def strip_jsonc(text: str) -> str:
    """Remove // and /* */ comments and trailing commas, respecting strings."""
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1]); i += 2; continue
            if ch == '"':
                in_str = False
            i += 1; continue
        if ch == '"':
            in_str = True; out.append(ch); i += 1; continue
        if text.startswith("//", i):
            j = text.find("\n", i); i = n if j < 0 else j; continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2); i = n if j < 0 else j + 2; continue
        out.append(ch); i += 1
    return re.sub(r",(\s*[}\]])", r"\1", "".join(out))


class ParseError(Exception):
    pass


def load_json(path: Path) -> dict:
    if not path.exists() or path.stat().st_size == 0:
        return {}
    raw = path.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        try:
            data = json.loads(strip_jsonc(raw))
        except json.JSONDecodeError as e:
            raise ParseError(f"{path}: {e}") from None
    if not isinstance(data, dict):
        raise ParseError(f"{path}: top level is not an object")
    return data


def backup(path: Path) -> None:
    if path.exists():
        bak = path.with_name(path.name + ".kraken.bak")
        if not bak.exists():
            shutil.copy2(path, bak)


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    backup(path)
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o600
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def save_json(path: Path, data: dict) -> None:
    atomic_write(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


# ── the server spec ─────────────────────────────────────────────────────────
@dataclass
class Spec:
    name: str
    command: str
    args: list[str]
    env: dict[str, str] = field(default_factory=dict)
    timeout_s: int = 300


# ── client model ────────────────────────────────────────────────────────────
@dataclass
class Client:
    key: str
    label: str
    detect: Callable[[], bool]
    files: Callable[[], list[Path]]
    add: Callable[["Client", Spec, bool], str]
    remove: Callable[["Client", str, bool], bool]
    has: Callable[["Client", str], bool]


# Generic JSON "container" clients: {<container>: {<name>: entry}}
def json_client(key, label, detect, files, container, make_entry):
    def add(cl, spec, dry):
        msgs = []
        for path in cl.files():
            data = load_json(path)
            box = data.setdefault(container, {})
            if not isinstance(box, dict):
                raise ParseError(f"{path}: '{container}' is not an object")
            for legacy in LEGACY_NAMES:
                box.pop(legacy, None)
            box[spec.name] = make_entry(spec)
            if not dry:
                save_json(path, data)
            msgs.append(str(path).replace(str(HOME), "~"))
        return ", ".join(msgs)

    def remove(cl, name, dry):
        changed = False
        for path in cl.files():
            if not path.exists():
                continue
            data = load_json(path)
            box = data.get(container)
            if isinstance(box, dict) and name in box:
                del box[name]
                changed = True
                if not dry:
                    save_json(path, data)
        return changed

    def has(cl, name):
        for path in cl.files():
            try:
                box = load_json(path).get(container)
            except ParseError:
                continue
            if isinstance(box, dict) and name in box:
                return True
        return False

    return Client(key, label, detect, files, add, remove, has)


def std_entry(spec: Spec) -> dict:
    e = {"command": spec.command, "args": spec.args}
    if spec.env:
        e["env"] = spec.env
    return e


# ── Claude Code (prefers the official CLI) ──────────────────────────────────
CLAUDE_JSON = HOME / ".claude.json"

def _claude_add(cl, spec, dry):
    exe = which("claude")
    if exe:
        if dry:
            return "claude mcp add -s user " + spec.name
        for n in (*LEGACY_NAMES, spec.name):
            subprocess.run([exe, "mcp", "remove", "-s", "user", n],
                           capture_output=True, text=True, timeout=60)
        # name must precede -e: the -e option is variadic and would swallow it
        cmd = [exe, "mcp", "add", "-s", "user", spec.name]
        for k, v in spec.env.items():
            cmd += ["-e", f"{k}={v}"]
        cmd += ["--", spec.command, *spec.args]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout).strip() or "claude mcp add failed")
        return "claude mcp (user scope)"
    data = load_json(CLAUDE_JSON)
    box = data.setdefault("mcpServers", {})
    for legacy in LEGACY_NAMES:
        box.pop(legacy, None)
    box[spec.name] = {"type": "stdio", **std_entry(spec)}
    if not dry:
        save_json(CLAUDE_JSON, data)
    return "~/.claude.json"

def _claude_remove(cl, name, dry):
    exe = which("claude")
    if exe:
        if dry:
            return _claude_has(cl, name)
        r = subprocess.run([exe, "mcp", "remove", "-s", "user", name],
                           capture_output=True, text=True, timeout=60)
        return r.returncode == 0
    if not CLAUDE_JSON.exists():
        return False
    data = load_json(CLAUDE_JSON)
    if name in data.get("mcpServers", {}):
        del data["mcpServers"][name]
        if not dry:
            save_json(CLAUDE_JSON, data)
        return True
    return False

def _claude_has(cl, name):
    try:
        return name in load_json(CLAUDE_JSON).get("mcpServers", {})
    except ParseError:
        return False


# ── Codex (TOML, edited textually to keep the user's formatting) ───────────
CODEX_TOML = HOME / ".codex" / "config.toml"

def _toml_str(s: str) -> str:
    return json.dumps(s)  # JSON string escaping is valid TOML basic-string escaping

def _codex_strip(text: str, name: str) -> tuple[str, bool]:
    pat = re.compile(
        r"^\[mcp_servers\.(?:" + re.escape(name) + r"|\"" + re.escape(name) + r"\")(?:\.[^\]]+)?\][^\n]*\n"
        r"(?:(?!\[)[^\n]*\n?)*", re.M)
    new, n = pat.subn("", text)
    return new, n > 0

def _codex_add(cl, spec, dry):
    text = CODEX_TOML.read_text(encoding="utf-8") if CODEX_TOML.exists() else ""
    for n in (*LEGACY_NAMES, spec.name):
        text, _ = _codex_strip(text, n)
    block = [f"[mcp_servers.{spec.name}]",
             f"command = {_toml_str(spec.command)}",
             "args = [" + ", ".join(_toml_str(a) for a in spec.args) + "]",
             "startup_timeout_sec = 60",
             f"tool_timeout_sec = {spec.timeout_s}"]
    if spec.env:
        block.append(f"[mcp_servers.{spec.name}.env]")
        block += [f"{k} = {_toml_str(v)}" for k, v in spec.env.items()]
    text = text.rstrip() + ("\n\n" if text.strip() else "") + "\n".join(block) + "\n"
    if not dry:
        atomic_write(CODEX_TOML, text)
    return "~/.codex/config.toml"

def _codex_remove(cl, name, dry):
    if not CODEX_TOML.exists():
        return False
    text, changed = _codex_strip(CODEX_TOML.read_text(encoding="utf-8"), name)
    if changed and not dry:
        atomic_write(CODEX_TOML, text)
    return changed

def _codex_has(cl, name):
    return CODEX_TOML.exists() and _codex_strip(CODEX_TOML.read_text(encoding="utf-8"), name)[1]


# ── OpenCode ────────────────────────────────────────────────────────────────
def _opencode_files() -> list[Path]:
    d = XDG_CONFIG / "opencode"
    for n in ("opencode.json", "opencode.jsonc"):
        if (d / n).exists():
            return [d / n]
    return [d / "opencode.json"]

def _opencode_major() -> int:
    exe = which("opencode")
    if not exe:
        return 1
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=20).stdout
        m = re.search(r"(\d+)\.\d+", out)
        return int(m.group(1)) if m else 1
    except Exception:  # noqa: BLE001
        return 1


def _opencode_entry(spec: Spec) -> dict:
    e = {"type": "local", "command": [spec.command, *spec.args], "enabled": True,
         "timeout": 60000}
    if spec.env:
        e["environment"] = spec.env
    return e


def _opencode_v2_entry(spec: Spec) -> dict:
    e = {"type": "local", "command": [spec.command, *spec.args], "disabled": False,
         "timeout": {"startup": 60000, "catalog": 60000, "execution": spec.timeout_s * 1000}}
    if spec.env:
        e["environment"] = spec.env
    return e


def _opencode_box(data: dict, create: bool) -> dict | None:
    """OpenCode 1.x: mcp.<name>   ·   OpenCode 2.x: mcp.servers.<name>"""
    mcp = data.get("mcp")
    if mcp is None:
        if not create:
            return None
        mcp = data["mcp"] = {}
    if not isinstance(mcp, dict):
        raise ParseError("'mcp' is not an object")
    return mcp


def _opencode_add(cl, spec, dry):
    path = _opencode_files()[0]
    data = load_json(path)
    mcp = _opencode_box(data, True)
    v2 = _opencode_major() >= 2 or isinstance(mcp.get("servers"), dict)
    for n in (*LEGACY_NAMES, spec.name):  # drop entries in either layout
        mcp.pop(n, None)
        if isinstance(mcp.get("servers"), dict):
            mcp["servers"].pop(n, None)
    if v2:
        mcp.setdefault("servers", {})[spec.name] = _opencode_v2_entry(spec)
    else:
        mcp[spec.name] = _opencode_entry(spec)
    if not dry:
        save_json(path, data)
    return str(path).replace(str(HOME), "~") + (" (v2 format)" if v2 else "")


def _opencode_remove(cl, name, dry):
    path = _opencode_files()[0]
    if not path.exists():
        return False
    data = load_json(path)
    mcp = _opencode_box(data, False) or {}
    changed = mcp.pop(name, None) is not None
    if isinstance(mcp.get("servers"), dict):
        changed = (mcp["servers"].pop(name, None) is not None) or changed
    if changed and not dry:
        save_json(path, data)
    return changed


def _opencode_has(cl, name):
    try:
        mcp = _opencode_box(load_json(_opencode_files()[0]), False) or {}
    except ParseError:
        return False
    return name in mcp or name in (mcp.get("servers") or {})


# ── VS Code family ──────────────────────────────────────────────────────────
VSCODE_DIRS = ["Code", "Code - Insiders", "VSCodium", "Code - OSS"]

def _vscode_files() -> list[Path]:
    return [APP_CONFIG / d / "User" / "mcp.json"
            for d in VSCODE_DIRS if (APP_CONFIG / d / "User").is_dir()]

def _vscode_entry(spec: Spec) -> dict:
    return {"type": "stdio", **std_entry(spec)}


# ── registry ────────────────────────────────────────────────────────────────
def _exists(*paths: Path) -> bool:
    return any(p.exists() for p in paths)

CLIENTS: list[Client] = [
    Client("claude-code", "Claude Code",
           lambda: bool(which("claude")) or CLAUDE_JSON.exists(),
           lambda: [CLAUDE_JSON], _claude_add, _claude_remove, _claude_has),
    json_client("claude-desktop", "Claude Desktop",
                lambda: _exists(APP_CONFIG / "Claude"),
                lambda: [APP_CONFIG / "Claude" / "claude_desktop_config.json"],
                "mcpServers", std_entry),
    json_client("cursor", "Cursor",
                lambda: bool(which("cursor")) or _exists(HOME / ".cursor"),
                lambda: [HOME / ".cursor" / "mcp.json"], "mcpServers", std_entry),
    json_client("windsurf", "Windsurf",
                lambda: bool(which("windsurf")) or _exists(HOME / ".codeium" / "windsurf"),
                lambda: [HOME / ".codeium" / "windsurf" / "mcp_config.json"],
                "mcpServers", std_entry),
    json_client("vscode", "VS Code (Copilot)",
                lambda: bool(_vscode_files()),
                _vscode_files, "servers", _vscode_entry),
    json_client("gemini", "Gemini CLI",
                lambda: bool(which("gemini")) or _exists(HOME / ".gemini"),
                lambda: [HOME / ".gemini" / "settings.json"], "mcpServers",
                lambda s: {**std_entry(s), "timeout": s.timeout_s * 1000}),
    Client("codex", "Codex CLI",
           lambda: bool(which("codex")) or _exists(HOME / ".codex"),
           lambda: [CODEX_TOML], _codex_add, _codex_remove, _codex_has),
    Client("opencode", "OpenCode",
           lambda: bool(which("opencode")) or _exists(XDG_CONFIG / "opencode"),
           _opencode_files, _opencode_add, _opencode_remove, _opencode_has),
]


def select(only: str | None) -> list[Client]:
    if not only:
        return CLIENTS
    keys = {k.strip() for k in only.split(",") if k.strip()}
    unknown = keys - {c.key for c in CLIENTS}
    if unknown:
        sys.exit(f"unknown client(s): {', '.join(sorted(unknown))}")
    return [c for c in CLIENTS if c.key in keys]


# ── commands ────────────────────────────────────────────────────────────────
def cmd_detect(a) -> int:
    for c in select(a.only):
        if c.detect():
            ok(f"{c.label:<20} {DIM}{c.key}{R}")
        else:
            print(f"  {DIM}·  {c.label:<20} not found{R}")
    return 0


def cmd_install(a) -> int:
    env = dict(kv.split("=", 1) for kv in (a.env or []))
    spec = Spec(a.name, a.command, a.args or [], env)
    found = [c for c in select(a.only) if c.detect()]
    if not found:
        warn("no supported AI client detected — install one, then run: kraken clients install")
        return 0
    failures = 0
    for c in found:
        try:
            where = c.add(c, spec, a.dry_run)
            ok(f"{c.label:<20} {DIM}{where}{R}")
        except ParseError as e:
            failures += 1
            err(f"{c.label:<20} config is not valid JSON — left untouched ({e})")
        except Exception as e:  # noqa: BLE001 — report and keep going
            failures += 1
            err(f"{c.label:<20} {e}")
    return 1 if failures and failures == len(found) else 0


def cmd_remove(a) -> int:
    for c in select(a.only):
        for n in (a.name, *LEGACY_NAMES) if a.legacy else (a.name,):
            try:
                if c.remove(c, n, a.dry_run):
                    ok(f"{c.label:<20} removed {n}")
            except Exception as e:  # noqa: BLE001
                err(f"{c.label:<20} {e}")
    return 0


def cmd_status(a) -> int:
    for c in select(a.only):
        if not c.detect():
            continue
        try:
            reg = c.has(c, a.name)
        except Exception:  # noqa: BLE001
            reg = False
        mark = f"{GRN}registered{R}" if reg else f"{YL}not registered{R}"
        print(f"  {c.label:<20} {mark}")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="kraken clients", description="Register Kraken MCP in AI clients")
    p.add_argument("action", choices=["detect", "install", "remove", "status"])
    p.add_argument("--name", default=DEFAULT_NAME)
    p.add_argument("--only")
    p.add_argument("--command")
    p.add_argument("--args", nargs=argparse.REMAINDER)
    p.add_argument("--env", action="append", help="KEY=VALUE (repeatable)")
    p.add_argument("--legacy", action="store_true", help="also remove legacy socmd-ai entries")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    if a.action == "install" and not a.command:
        p.error("install needs --command")
    return {"detect": cmd_detect, "install": cmd_install,
            "remove": cmd_remove, "status": cmd_status}[a.action](a)


if __name__ == "__main__":
    sys.exit(main())
