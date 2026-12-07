"""
Kraken AI — cross-platform control core (Linux + Windows)
==========================================================

Everything the CLI, the GUI and the installers do goes through this module:
server lifecycle, health, autostart, dependency setup, MCP self-test, launcher
shortcuts and AI-client registration.

Only the Python standard library is required. `psutil` is used when it is
importable (it is inside the Kraken venv) for more precise process handling.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

IS_WIN = os.name == "nt"
IS_LINUX = sys.platform.startswith("linux")

# ── paths ───────────────────────────────────────────────────────────────────
APP_DIR = Path(__file__).resolve().parent
REPO = APP_DIR.parent
ROOT = REPO / "kraken"                       # the application (servers, tools)
HOME = Path.home()


def _writable(p: Path) -> bool:
    try:
        p.mkdir(parents=True, exist_ok=True)
        probe = p / ".kraken-write-test"
        probe.write_text("x")
        probe.unlink()
        return True
    except OSError:
        return False


def _data_dir() -> Path:
    """Where the venv, logs, sessions and downloaded tools live.

    A git checkout or the Windows per-user install is writable, so data stays
    next to the code. A system package (.deb → /opt/kraken) is read-only, so
    each user gets ~/.local/share/kraken (Windows: %LOCALAPPDATA%\\Kraken).
    """
    if os.environ.get("KRAKEN_DATA_DIR"):
        return Path(os.environ["KRAKEN_DATA_DIR"])
    if _writable(ROOT):
        return ROOT
    if IS_WIN:
        return Path(os.environ.get("LOCALAPPDATA", HOME / "AppData/Local")) / "Kraken"
    return Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share")) / "kraken"


DATA = _data_dir()
# Installed from a system package (.deb → /opt/kraken): the package already
# provides /usr/bin/kraken and the menu entry, so don't create per-user copies.
SYSTEM_INSTALL = not IS_WIN and DATA != ROOT and str(REPO).startswith(("/opt/", "/usr/"))
DATA.mkdir(parents=True, exist_ok=True)
os.environ["KRAKEN_DATA_DIR"] = str(DATA)    # inherited by servers we spawn
VENV = Path(os.environ.get("KRAKEN_VENV", DATA / "kraken_env"))
TOOLS_BIN = DATA / "toolbin"                 # tools downloaded by `kraken tools`
VENV_PY = VENV / ("Scripts/python.exe" if IS_WIN else "bin/python3")
VENV_PYW = VENV / ("Scripts/pythonw.exe" if IS_WIN else "bin/python3")
SERVER_SCRIPT = ROOT / "kraken_server.py"
MCP_SCRIPT = ROOT / "kraken_mcp_server.py"
LOG_DIR = DATA / "logs"
LOG_FILE = LOG_DIR / "kraken_mcp_server_autostart.log"
PIDFILE = DATA / ".kraken_api.pid"
REQS = ROOT / "requirements.txt"
STAMP = VENV / ".kraken-requirements.sha"
ASSETS = ROOT / "assets"
ICON_PNG = ASSETS / "kraken-logo.png"
ICON_ICO = ASSETS / "kraken.ico"
MCP_NAME = "kraken-ai"

HOST = os.environ.get("KRAKEN_HOST", "127.0.0.1")
PORT = int(os.environ.get("KRAKEN_PORT", "8888"))
URL = os.environ.get("KRAKEN_SERVER_URL", f"http://{HOST}:{PORT}").rstrip("/")


def version() -> str:
    try:
        for line in (ROOT / "setup.py").read_text(encoding="utf-8").splitlines():
            if line.startswith("VERSION"):
                return line.split("=", 1)[1].strip().strip("\"'")
    except OSError:
        pass
    return "?"


Log = Callable[[str], None]


def _noop(_: str) -> None:
    pass


# Hide console windows for helper processes on Windows.
_NO_WINDOW = 0x08000000 if IS_WIN else 0
# Servers must find pip-installed tools (venv) and downloaded tools (toolbin).
VENV_BIN = VENV / ("Scripts" if IS_WIN else "bin")
os.environ["PATH"] = os.pathsep.join(
    [str(TOOLS_BIN), str(VENV_BIN)] +
    [p for p in os.environ.get("PATH", "").split(os.pathsep)
     if p and p not in (str(TOOLS_BIN), str(VENV_BIN))])
# Child Pythons must speak UTF-8 (the code base logs emoji; cp1252 would crash).
os.environ.setdefault("PYTHONUTF8", "1")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")


def run(cmd: list[str], log: Log = _noop, timeout: float | None = None,
        env: dict | None = None, cwd: Path | None = None) -> int:
    """Run a command, streaming each output line to `log`. Returns exit code."""
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
        text=True, encoding="utf-8", errors="replace", env=env,
        cwd=str(cwd) if cwd else None, creationflags=_NO_WINDOW)
    start = time.monotonic()
    assert proc.stdout is not None
    for line in proc.stdout:
        line = line.rstrip()
        if line:
            log(line)
        if timeout and time.monotonic() - start > timeout:
            proc.kill()
            break
    return proc.wait()


# ── health ──────────────────────────────────────────────────────────────────
def health(timeout: float = 3.0) -> dict | None:
    """Return the /health JSON, or None if the server is not answering."""
    try:
        with urllib.request.urlopen(URL + "/health", timeout=timeout) as r:
            if 200 <= r.status < 300:
                try:
                    return json.loads(r.read().decode("utf-8", "replace")) or {}
                except ValueError:
                    return {}
    except (urllib.error.URLError, OSError, ValueError):
        pass
    return None


def healthy() -> bool:
    return health() is not None


def port_open(host: str = HOST, port: int = PORT) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


def env_ready() -> bool:
    if not VENV_PY.exists():
        return False
    r = subprocess.run([str(VENV_PY), "-c", "import flask, requests, psutil, mcp, bs4"],
                       capture_output=True, creationflags=_NO_WINDOW)
    return r.returncode == 0


# ── process discovery ───────────────────────────────────────────────────────
def _psutil():
    try:
        import psutil  # type: ignore
        return psutil
    except ImportError:
        return None


def _is_kraken_server(pid: int) -> bool:
    ps = _psutil()
    if ps:
        try:
            p = ps.Process(pid)
            if p.status() == ps.STATUS_ZOMBIE:
                return False
            return any("kraken_server" in a for a in p.cmdline())
        except (ps.Error, OSError):
            return False
    if IS_LINUX:
        try:
            st = Path(f"/proc/{pid}/status").read_text()
            if "\nState:\tZ" in st:
                return False
            return b"kraken_server" in Path(f"/proc/{pid}/cmdline").read_bytes()
        except OSError:
            return False
    return False


def _port_owners() -> list[int]:
    ps = _psutil()
    pids: set[int] = set()
    if ps:
        try:
            for c in ps.net_connections(kind="tcp"):
                if c.laddr and c.laddr.port == PORT and c.status == ps.CONN_LISTEN and c.pid:
                    pids.add(c.pid)
        except (ps.Error, OSError):
            pass
    if not pids and IS_LINUX and shutil.which("ss"):
        try:
            out = subprocess.run(["ss", "-ltnpH", f"sport = :{PORT}"], capture_output=True,
                                 text=True, timeout=3).stdout
            for tok in out.replace(",", " ").split():
                if tok.startswith("pid="):
                    pids.add(int(tok[4:]))
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
    if not pids and IS_WIN:
        try:
            out = subprocess.run(["netstat", "-ano", "-p", "tcp"], capture_output=True,
                                 text=True, timeout=5, creationflags=_NO_WINDOW).stdout
            for line in out.splitlines():
                parts = line.split()
                if len(parts) >= 5 and parts[3].upper() == "LISTENING" \
                        and parts[1].rsplit(":", 1)[-1] == str(PORT):
                    pids.add(int(parts[4]))
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
    return sorted(pids)


def server_pid() -> int | None:
    for pid in _port_owners():
        if _is_kraken_server(pid) or (IS_WIN and not _psutil()):
            return pid
    try:
        pid = int(PIDFILE.read_text().strip())
        if _is_kraken_server(pid):
            return pid
    except (OSError, ValueError):
        pass
    PIDFILE.unlink(missing_ok=True)
    return None


def _kill(pid: int) -> None:
    ps = _psutil()
    if ps:
        try:
            p = ps.Process(pid)
            procs = [p, *p.children(recursive=True)]
            for q in procs:
                q.terminate()
            _, alive = ps.wait_procs(procs, timeout=5)
            for q in alive:
                q.kill()
            return
        except ps.Error:
            return
    if IS_WIN:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True,
                       creationflags=_NO_WINDOW)
        return
    try:
        os.kill(pid, signal.SIGTERM)
        for _ in range(20):
            time.sleep(0.25)
            os.kill(pid, 0)
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


# ── autostart ───────────────────────────────────────────────────────────────
UNIT = "kraken.service"
XDG_CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
UNIT_FILE = XDG_CONFIG / "systemd" / "user" / UNIT
XDG_AUTOSTART = XDG_CONFIG / "autostart" / "kraken.desktop"
WIN_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
WIN_RUN_VALUE = "KrakenAI"


def _systemd() -> bool:
    if not IS_LINUX or not shutil.which("systemctl"):
        return False
    return subprocess.run(["systemctl", "--user", "show-environment"],
                          capture_output=True).returncode == 0


def _sysctl(*args: str) -> int:
    return subprocess.run(["systemctl", "--user", *args], capture_output=True).returncode


def _unit_ours() -> bool:
    """The user service belongs to *this* install (same program and port)."""
    try:
        text = UNIT_FILE.read_text()
    except OSError:
        return False
    return str(SERVER_SCRIPT) in text and f"--port {PORT}" in text


def unit_enabled() -> bool:
    return _systemd() and _unit_ours() and _sysctl("is-enabled", "--quiet", UNIT) == 0


def unit_active() -> bool:
    return _systemd() and _unit_ours() and _sysctl("is-active", "--quiet", UNIT) == 0


def autostart_state() -> str:
    """'systemd', 'desktop', 'registry' or '' (off)."""
    if IS_WIN:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WIN_RUN_KEY) as k:
                winreg.QueryValueEx(k, WIN_RUN_VALUE)
                return "registry"
        except OSError:
            return ""
    if unit_enabled():
        return "systemd"
    if XDG_AUTOSTART.exists():
        return "desktop"
    return ""


def _cli_cmd(*args: str, windowless: bool = False) -> list[str]:
    py = VENV_PYW if (windowless and IS_WIN) else VENV_PY
    return [str(py), str(APP_DIR / "cli.py"), *args]


def set_autostart(on: bool, log: Log = print) -> None:
    if IS_WIN:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, WIN_RUN_KEY) as k:
            if on:
                cmd = subprocess.list2cmdline(_cli_cmd("start", "--quiet", windowless=True))
                winreg.SetValueEx(k, WIN_RUN_VALUE, 0, winreg.REG_SZ, cmd)
                log("✔ autostart on — starts at Windows sign-in")
            else:
                try:
                    winreg.DeleteValue(k, WIN_RUN_VALUE)
                except OSError:
                    pass
                log("✔ autostart off")
        return

    if on:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        if _systemd():
            UNIT_FILE.parent.mkdir(parents=True, exist_ok=True)
            UNIT_FILE.write_text(f"""[Unit]
Description=Kraken AI API server (MCP backend)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory={DATA}
Environment=PYTHONUNBUFFERED=1
Environment=KRAKEN_DATA_DIR={DATA}
Environment=PYTHONPATH={ROOT}
Environment="PATH={os.environ['PATH']}"
Environment=PYTHONUTF8=1
Environment=KRAKEN_HOST={HOST}
Environment=KRAKEN_PORT={PORT}
ExecStart={VENV_PY} {SERVER_SCRIPT} --host {HOST} --port {PORT}
Restart=on-failure
RestartSec=5
StandardOutput=append:{LOG_FILE}
StandardError=append:{LOG_FILE}

[Install]
WantedBy=default.target
""")
            _sysctl("daemon-reload")
            # hand the port over to systemd if a manually started server runs
            if not unit_active() and server_pid():
                stop(log=_noop)
            if _sysctl("enable", "--now", UNIT) != 0:
                raise RuntimeError(f"could not enable {UNIT} — see: journalctl --user -u {UNIT}")
            XDG_AUTOSTART.unlink(missing_ok=True)
            log(f"✔ autostart on — systemd user service {UNIT} (starts at login, restarts on crash)")
        else:
            XDG_AUTOSTART.parent.mkdir(parents=True, exist_ok=True)
            XDG_AUTOSTART.write_text(
                "[Desktop Entry]\nType=Application\nName=Kraken AI server\n"
                f"Exec={_shell_join(_cli_cmd('start', '--quiet'))}\nIcon={ICON_PNG}\n"
                "Terminal=false\nNoDisplay=true\nX-GNOME-Autostart-enabled=true\n")
            log("✔ autostart on — desktop autostart entry")
    else:
        if _systemd() and _unit_ours():
            _sysctl("disable", "--now", UNIT)
            UNIT_FILE.unlink(missing_ok=True)
            _sysctl("daemon-reload")
        XDG_AUTOSTART.unlink(missing_ok=True)
        log("✔ autostart off")


def _shell_join(args: Iterable[str]) -> str:
    import shlex
    return " ".join(shlex.quote(a) for a in args)


# ── server lifecycle ────────────────────────────────────────────────────────
def start(log: Log = print, timeout: float = 60) -> bool:
    if healthy():
        log(f"✔ Kraken API already running at {URL}")
        return True
    if not VENV_PY.exists():
        raise RuntimeError("Python environment missing — run setup first")
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    if unit_enabled():
        log(f"→ starting via systemd ({UNIT})…")
        _sysctl("start", UNIT)
    else:
        if port_open():
            raise RuntimeError(f"port {PORT} is used by another program — set KRAKEN_PORT")
        log(f"→ starting Kraken API ({URL})…")
        # kraken_mcp_server.py --autostart-only spawns the server detached and
        # waits for /health; it handles Windows/Linux detaching itself.
        run([str(VENV_PY), str(MCP_SCRIPT), "--server", URL, "--autostart-only"],
            log=_noop, timeout=timeout + 15, cwd=DATA)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if healthy():
            log(f"✔ healthy — {URL}/health")
            return True
        time.sleep(1)
    raise RuntimeError(f"server did not become healthy — see {LOG_FILE}")


def stop(log: Log = print) -> bool:
    stopped = False
    if unit_active():
        _sysctl("stop", UNIT)
        stopped = True
    pid = server_pid()
    if pid:
        _kill(pid)
        stopped = True
    PIDFILE.unlink(missing_ok=True)
    log("✔ stopped" if stopped else "• not running")
    return stopped


def restart(log: Log = print) -> bool:
    stop(log)
    for _ in range(20):
        if not port_open():
            break
        time.sleep(0.25)
    return start(log)


def tail_log(n: int = 200) -> str:
    try:
        with open(LOG_FILE, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 200_000))
            data = f.read().decode("utf-8", "replace")
        return "\n".join(data.splitlines()[-n:])
    except OSError:
        return ""


# ── dependency setup ────────────────────────────────────────────────────────
CORE_PKGS = ["flask", "requests>=2.31", "psutil<6", "mcp>=1.2,<2.0", "cryptography<43",
             "beautifulsoup4", "aiohttp", "python-dotenv", "brotli", "redis", "uvicorn",
             "selenium", "webdriver-manager", "pympler", "bcrypt==4.0.1"]
WIN_SKIP = ("gunicorn", "gevent", "pwntools", "angr")  # POSIX-only or no wheels


def _req_hash() -> str:
    return hashlib.sha256(REQS.read_bytes()).hexdigest()


def deps_current() -> bool:
    try:
        return STAMP.read_text().strip() == _req_hash() and env_ready()
    except OSError:
        return False


def setup(log: Log = print, force: bool = False) -> None:
    if sys.version_info < (3, 10):
        raise RuntimeError("Python 3.10 or newer is required")
    for d in ("logs", "memory", "sessions", "awareness", "cache"):
        (DATA / d).mkdir(exist_ok=True)
    if not force and deps_current():
        log("✔ dependencies already up to date")
        return
    if not VENV_PY.exists():
        log(f"→ creating Python environment ({VENV})…")
        import venv
        try:
            venv.EnvBuilder(with_pip=True, upgrade_deps=False).create(VENV)
        except Exception as e:  # noqa: BLE001
            hint = "" if IS_WIN else " — install it: sudo apt install python3-venv"
            raise RuntimeError(f"venv creation failed: {e}{hint}") from None
    pip = [str(VENV_PY), "-m", "pip", "--disable-pip-version-check"]
    log("→ installing dependencies (a few minutes the first time)…")
    run([*pip, "install", "-q", "-U", "pip", "wheel"], log)
    reqs = REQS
    if IS_WIN:
        lines = [l for l in REQS.read_text(encoding="utf-8").splitlines()
                 if not l.strip().lower().startswith(WIN_SKIP)]
        reqs = VENV / "requirements-windows.txt"
        reqs.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if run([*pip, "install", "-r", str(reqs)], log) != 0:
        log("! some optional packages failed — installing the core set")
        if run([*pip, "install", *CORE_PKGS], log) != 0:
            raise RuntimeError("core dependency install failed (check your internet connection)")
    if not env_ready():
        raise RuntimeError("import check failed after install")
    STAMP.write_text(_req_hash())
    log("✔ dependencies OK")


# ── MCP self-test ───────────────────────────────────────────────────────────
@dataclass
class McpResult:
    ok: bool
    server: str = ""
    tools: int = 0
    sample: list[str] | None = None
    error: str = ""


def mcp_check(wait: float = 25) -> McpResult:
    if not VENV_PY.exists():
        return McpResult(False, error="Python environment missing")
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                    "clientInfo": {"name": "kraken-check", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    ]
    proc = subprocess.Popen([str(VENV_PY), str(MCP_SCRIPT), "--server", URL],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                            cwd=str(DATA), creationflags=_NO_WINDOW)
    res = McpResult(False, error="no answer from MCP server")
    done = threading.Event()

    def reader():
        assert proc.stdout is not None
        for line in proc.stdout:
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if m.get("id") == 1:
                si = m.get("result", {}).get("serverInfo", {})
                res.server = f"{si.get('name', '?')} {si.get('version', '')}".strip()
            elif m.get("id") == 2:
                tools = m.get("result", {}).get("tools", [])
                res.ok, res.tools, res.error = True, len(tools), ""
                res.sample = [t["name"] for t in tools[:6]]
                done.set()
                return

    threading.Thread(target=reader, daemon=True).start()
    try:
        assert proc.stdin is not None
        for m in msgs:
            proc.stdin.write(json.dumps(m) + "\n")
            proc.stdin.flush()
        done.wait(wait)
    except OSError as e:
        res.error = str(e)
    finally:
        try:
            proc.stdin.close()  # type: ignore[union-attr]
        except OSError:
            pass
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
    return res


# ── prompt queue (terminal bridge) ──────────────────────────────────────────
def submit_prompt(text: str) -> dict:
    req = urllib.request.Request(URL + "/api/terminal/submit",
                                 data=json.dumps({"prompt": text}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode())


def queue_status() -> dict:
    with urllib.request.urlopen(URL + "/api/terminal/status", timeout=5) as r:
        return json.loads(r.read().decode())


# ── AI clients ──────────────────────────────────────────────────────────────
def mcp_spec():
    from clients import Spec  # type: ignore  # same folder
    return Spec(MCP_NAME, str(VENV_PY), [str(MCP_SCRIPT), "--server", URL],
                {"KRAKEN_SERVER_URL": URL, "PYTHONUTF8": "1"})


# ── launchers / shortcuts ───────────────────────────────────────────────────
def gui_cmd() -> list[str]:
    py = VENV_PYW if VENV_PYW.exists() else Path(sys.executable)
    return [str(py), str(APP_DIR / "gui.py")]


def _xdg_desktop_dir() -> Path:
    try:
        out = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True,
                             timeout=5).stdout.strip()
        if out and out != str(HOME):
            return Path(out)
    except (OSError, subprocess.TimeoutExpired):
        pass
    return HOME / "Desktop"


def _desktop_entry(exec_cmd: str) -> str:
    return f"""[Desktop Entry]
Type=Application
Version=1.0
Name=Kraken AI
GenericName=AI Security Assistant
Comment=Control panel for the Kraken AI MCP server
Exec={exec_cmd} gui
Icon=kraken
Terminal=false
Categories=Utility;Security;
Keywords=security;pentest;ai;mcp;
StartupWMClass=Kraken AI
Actions=terminal;start;stop;

[Desktop Action terminal]
Name=Prompt terminal
Exec=x-terminal-emulator -e {exec_cmd} terminal

[Desktop Action start]
Name=Start server
Exec={exec_cmd} start

[Desktop Action stop]
Name=Stop server
Exec={exec_cmd} stop
"""


def desktop_icon_path() -> Path:
    return _xdg_desktop_dir() / "kraken-ai.desktop"


def install_desktop_icon(log: Log = print) -> None:
    """Put a double-clickable Kraken AI icon on the Linux desktop."""
    exec_cmd = "kraken" if SYSTEM_INSTALL else str(REPO / "bin" / "kraken")
    icons = HOME / ".local/share/icons/hicolor/256x256/apps"
    icons.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ICON_PNG, icons / "kraken.png")
    desk = desktop_icon_path()
    desk.parent.mkdir(parents=True, exist_ok=True)
    desk.write_text(_desktop_entry(exec_cmd))
    desk.chmod(0o755)
    # Desktops refuse to run untrusted launchers: mark it trusted for GNOME
    # (metadata::trusted) and Xfce/Kali (metadata::xfce-exe-checksum).
    if shutil.which("gio"):
        sha = hashlib.sha256(desk.read_bytes()).hexdigest()
        subprocess.run(["gio", "set", str(desk), "metadata::trusted", "true"],
                       capture_output=True)
        subprocess.run(["gio", "set", "-t", "string", str(desk),
                        "metadata::xfce-exe-checksum", sha], capture_output=True)
    log(f"✔ desktop icon: {desk}")


def install_launchers(log: Log = print) -> None:
    if IS_WIN:
        _win_shortcuts(log)
        _win_path(add=True, log=log)
        return
    install_desktop_icon(log)
    if SYSTEM_INSTALL:
        log("✔ menu entry and 'kraken' command provided by the system package")
        return
    apps = HOME / ".local/share/applications"
    icons = HOME / ".local/share/icons/hicolor/256x256/apps"
    bindir = HOME / ".local/bin"
    apps.mkdir(parents=True, exist_ok=True)
    icons.mkdir(parents=True, exist_ok=True)
    bindir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ICON_PNG, icons / "kraken.png")
    kraken = REPO / "bin" / "kraken"
    (apps / "kraken.desktop").write_text(_desktop_entry(str(kraken)))
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(apps)], capture_output=True)
    for name in ("kraken", "kraken-mcp", "kraken-server"):
        link = bindir / name
        if link.is_symlink() or link.exists():
            link.unlink()
        link.symlink_to(kraken)
    for old in ("socmd", "socmd-mcp", "socmd-mcp-server", "socmd-server", "socmd-status"):
        f = bindir / old
        try:
            if f.is_file() and "socmd" in f.read_text(errors="ignore").lower():
                f.unlink()
                log(f"✔ removed old launcher {old}")
        except OSError:
            pass
    log("✔ 'Kraken AI' added to the applications menu, 'kraken' command in ~/.local/bin")


def remove_launchers(log: Log = print) -> None:
    if IS_WIN:
        for lnk in _win_shortcut_paths():
            lnk.unlink(missing_ok=True)
        _win_path(add=False, log=log)
        return
    desktop_icon_path().unlink(missing_ok=True)
    if SYSTEM_INSTALL:
        return
    (HOME / ".local/share/applications/kraken.desktop").unlink(missing_ok=True)
    (HOME / ".local/share/icons/hicolor/256x256/apps/kraken.png").unlink(missing_ok=True)
    target = (REPO / "bin" / "kraken").resolve()
    for name in ("kraken", "kraken-mcp", "kraken-server"):
        link = HOME / ".local/bin" / name
        if link.is_symlink() and link.resolve() == target:
            link.unlink()


def _win_shortcut_paths() -> list[Path]:
    appdata = Path(os.environ.get("APPDATA", HOME / "AppData/Roaming"))
    start_menu = appdata / "Microsoft/Windows/Start Menu/Programs"
    desktop = _win_desktop()
    return [start_menu / "Kraken AI.lnk", desktop / "Kraken AI.lnk"]


def _win_desktop() -> Path:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            return Path(os.path.expandvars(winreg.QueryValueEx(k, "Desktop")[0]))
    except OSError:
        return HOME / "Desktop"


def _win_shortcuts(log: Log) -> None:
    target, script = gui_cmd()
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:K_LNK);"
          "$s.TargetPath=$env:K_TARGET;$s.Arguments=$env:K_ARGS;"
          "$s.WorkingDirectory=$env:K_DIR;$s.IconLocation=$env:K_ICON;"
          "$s.Description='Kraken AI control panel';$s.Save()")
    for lnk in _win_shortcut_paths():
        lnk.parent.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ, K_LNK=str(lnk), K_TARGET=target, K_ARGS=f'"{script}"',
                   K_DIR=str(REPO), K_ICON=str(ICON_ICO))
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                            "-Command", ps], env=env, capture_output=True, text=True,
                           creationflags=_NO_WINDOW)
        if r.returncode != 0:
            log(f"! could not create shortcut {lnk.name}: {r.stderr.strip()[:200]}")
    log("✔ 'Kraken AI' added to the Start menu and desktop")


def _win_path(add: bool, log: Log) -> None:
    """Add/remove <repo>\\bin to the user PATH so `kraken` works in any terminal."""
    import winreg
    bindir = str(REPO / "bin")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0,
                        winreg.KEY_READ | winreg.KEY_WRITE) as k:
        try:
            cur, typ = winreg.QueryValueEx(k, "Path")
        except OSError:
            cur, typ = "", winreg.REG_EXPAND_SZ
        parts = [p for p in cur.split(";") if p]
        have = any(os.path.normcase(p.rstrip("\\")) == os.path.normcase(bindir) for p in parts)
        if add and not have:
            parts.append(bindir)
        elif not add and have:
            parts = [p for p in parts if os.path.normcase(p.rstrip("\\")) != os.path.normcase(bindir)]
        else:
            return
        winreg.SetValueEx(k, "Path", 0, typ, ";".join(parts))
    try:  # tell Explorer/new terminals that the environment changed
        import ctypes
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x1A, 0, "Environment", 2, 5000, None)
    except Exception:  # noqa: BLE001
        pass
    if add:
        log("✔ 'kraken' command added to your PATH (open a new terminal)")
