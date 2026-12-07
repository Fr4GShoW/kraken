#!/usr/bin/env python3
"""
Kraken AI — MCP Server entry point (stdio transport)  ·  v4.6.1 "VoidSpectre"
═════════════════════════════════════════════════════════════════════════════

This is the single executable that MCP hosts (OpenCode, Claude Code, VS Code,
Windsurf, ...) should launch. It does three things, in order:

  1. Re-exec itself under the project virtualenv (`kraken_env/`) so the host
     does not have to know which interpreter has the dependencies installed.
  2. Make sure the Kraken API server (`kraken_server.py`, http://127.0.0.1:8888)
     is reachable — if it is not, it starts it detached and waits for /health.
     The API server's output goes to `logs/kraken_mcp_server_autostart.log` so
     that stdout stays reserved for the MCP protocol.
  3. Hand over to `kraken_mcp.main()`, which serves the MCP tool surface over
     stdio. While serving, a background watchdog thread keeps the API server
     alive: if it ever dies, the watchdog restarts it automatically.

Nothing is ever written to stdout except MCP protocol frames: MCP hosts treat
any stray byte on stdout as a protocol violation and drop the connection.

Usage
-----
    ./kraken_mcp_server.py                         # stdio MCP server (default)
    ./kraken_mcp_server.py --server http://127.0.0.1:8888
    ./kraken_mcp_server.py --no-autostart           # never spawn the API server
    ./kraken_mcp_server.py --autostart-only         # just bring the API up & exit

Environment
-----------
    KRAKEN_SERVER_URL   API base URL      (default http://127.0.0.1:8888)
    KRAKEN_HOST         API bind host     (default 127.0.0.1)
    KRAKEN_PORT         API port          (default 8888)
    KRAKEN_NO_AUTOSTART 1 = skip autostart (same as --no-autostart)
    KRAKEN_AUTOSTART_TIMEOUT  seconds to wait for /health (default 45)
"""

from __future__ import annotations

import argparse
import logging
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
IS_WIN = os.name == "nt"
# Writable data (venv, logs, pidfile, sessions). Defaults to the project dir;
# the app sets KRAKEN_DATA_DIR when the code lives in a read-only location.
DATA_DIR = Path(os.environ.get("KRAKEN_DATA_DIR", PROJECT_DIR))
VENV_DIR = Path(os.environ.get("KRAKEN_VENV", DATA_DIR / "kraken_env"))
VENV_PY = VENV_DIR / ("Scripts/python.exe" if IS_WIN else "bin/python3")
SERVER_SCRIPT = PROJECT_DIR / "kraken_server.py"
MCP_SCRIPT = PROJECT_DIR / "kraken_mcp.py"
LOG_DIR = DATA_DIR / "logs"
AUTOSTART_LOG = LOG_DIR / "kraken_mcp_server_autostart.log"
PIDFILE = DATA_DIR / ".kraken_api.pid"

DEFAULT_SERVER = os.environ.get("KRAKEN_SERVER_URL", "http://127.0.0.1:8888")
AUTOSTART_TIMEOUT = float(os.environ.get("KRAKEN_AUTOSTART_TIMEOUT", "45"))
WATCHDOG_INTERVAL = float(os.environ.get("KRAKEN_WATCHDOG_INTERVAL", "5"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s.%(msecs)03d %(name)s %(levelname)s %(message)s",
    datefmt="%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stderr)],
)
logger = logging.getLogger("kraken_mcp_server")

# ─────────────────────────────────────────────────────────────────────────────
# 1. Interpreter bootstrap
# ─────────────────────────────────────────────────────────────────────────────

def _same_file(a: Path, b: Path) -> bool:
    try:
        return a.resolve() == b.resolve()
    except OSError:
        return False


def ensure_venv_interpreter() -> None:
    """Re-exec under the project venv if we were started with another Python."""
    if not VENV_PY.exists():
        logger.warning("⚠️  Project venv not found at %s — using %s",
                       VENV_DIR, sys.executable)
        return

    if _same_file(Path(sys.executable), VENV_PY):
        return

    if os.environ.get("KRAKEN_VENV_BOOTSTRAPPED") == "1":
        return

    env = dict(os.environ)
    env["KRAKEN_VENV_BOOTSTRAPPED"] = "1"
    env["VIRTUAL_ENV"] = str(VENV_DIR)
    env.setdefault("PYTHONUTF8", "1")
    env["PYTHONPATH"] = os.pathsep.join(
        p for p in [str(PROJECT_DIR), env.get("PYTHONPATH", "")] if p
    )
    logger.info("🐍 Bootstrapping project venv: %s", VENV_PY)
    if IS_WIN:
        # Windows has no real exec(): os.execve spawns a child and exits, which
        # MCP hosts see as the server dying. Run the venv interpreter as a
        # child that inherits stdio and mirror its exit code instead.
        try:
            rc = subprocess.call([str(VENV_PY), str(Path(__file__).resolve()),
                                  *sys.argv[1:]], env=env)
        except OSError as exc:
            logger.error("💥 Could not start %s: %s", VENV_PY, exc)
            rc = 1
        sys.exit(rc)
    try:
        os.execve(str(VENV_PY), [str(VENV_PY), str(Path(__file__).resolve()),
                                 *sys.argv[1:]], env)
    except OSError as exc:
        logger.error("💥 Could not exec %s: %s", VENV_PY, exc)
        sys.exit(1)


# ─────────────────────────────────────────────────────────────────────────────
# 2. API server helpers
# ─────────────────────────────────────────────────────────────────────────────

def api_base_url(raw: str) -> str:
    return raw.rstrip("/")


def is_api_healthy(base_url: str, timeout: float = 3.0) -> bool:
    """GET <base>/health. Returns True on any 2xx/JSON answer."""
    try:
        with urllib.request.urlopen(base_url + "/health", timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError,
            ConnectionError, socket.timeout, OSError):
        return False


def _port_is_open(host: str, port: int, timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _split_base_url(base_url: str) -> tuple[str, int]:
    """Parse host/port out of http://host:port."""
    bare = base_url.split("://", 1)[-1]
    bare = bare.split("/", 1)[0]
    if bare.startswith("["):
        host, _, rest = bare[1:].partition("]")
        port = int(rest.lstrip(":") or 80) if rest else 80
        return host, port
    host, _, port_s = bare.rpartition(":")
    if not host:
        return "127.0.0.1", 8888
    return host, int(port_s or (443 if base_url.startswith("https") else 80))


def _read_pidfile() -> int | None:
    try:
        return int(PIDFILE.read_text().strip())
    except (OSError, ValueError):
        return None


def _write_pidfile(pid: int) -> None:
    try:
        PIDFILE.write_text(str(pid))
    except OSError:
        pass


def _clear_pidfile() -> None:
    try:
        PIDFILE.unlink(missing_ok=True)
    except OSError:
        pass


def _pid_is_alive(pid: int) -> bool:
    """True if pid exists and is not a zombie."""
    try:
        import psutil
        try:
            return psutil.Process(pid).status() != psutil.STATUS_ZOMBIE
        except psutil.Error:
            return False
    except ImportError:
        pass
    if IS_WIN:  # never os.kill(pid, 0) on Windows: it terminates the process
        return False
    try:
        with open(f"/proc/{pid}/stat", "r") as f:
            state = f.read().split(" ")[2]
        return state != "Z"
    except (OSError, IndexError, ValueError):
        return False


def start_api_server(base_url: str) -> subprocess.Popen | None:
    """Spawn kraken_server.py detached, logging to AUTOSTART_LOG.

    Returns None if the port is already owned (someone else is listening).
    """
    if not SERVER_SCRIPT.exists():
        logger.error("💥 Server script not found: %s", SERVER_SCRIPT)
        return None

    host, port = _split_base_url(base_url)

    # Never double-bind.
    if _port_is_open(host, port):
        logger.warning("   %s:%s already owned — not spawning a duplicate",
                       host, port)
        return None

    LOG_DIR.mkdir(parents=True, exist_ok=True)

    env = dict(os.environ)
    env.setdefault("KRAKEN_HOST", host)
    env.setdefault("KRAKEN_PORT", str(port))
    env["PYTHONPATH"] = os.pathsep.join(
        p for p in [str(PROJECT_DIR), env.get("PYTHONPATH", "")] if p
    )
    env["PYTHONUNBUFFERED"] = "1"
    env["KRAKEN_DATA_DIR"] = str(DATA_DIR)
    # pip-installed tools (venv) and downloaded tools (toolbin) must be on PATH
    venv_bin = VENV_DIR / ("Scripts" if IS_WIN else "bin")
    env["PATH"] = os.pathsep.join([str(DATA_DIR / "toolbin"), str(venv_bin),
                                   env.get("PATH", "")])
    env["PYTHONUTF8"] = "1"            # emoji-safe logs on Windows consoles/files
    env["PYTHONIOENCODING"] = "utf-8"

    cmd = [sys.executable, str(SERVER_SCRIPT), "--host", host, "--port", str(port)]
    logger.info("🚀 Starting Kraken API server → %s", " ".join(cmd))

    if IS_WIN:
        # Own process group, no console window, and break away from the MCP
        # host's job object so the API outlives the editor that started it.
        base = 0x00000200 | 0x08000000          # NEW_PROCESS_GROUP | NO_WINDOW
        attempts = [{"creationflags": base | 0x01000000}, {"creationflags": base}]
    else:
        attempts = [{"start_new_session": True}]
    proc = None
    try:
        with open(AUTOSTART_LOG, "ab") as logf:
            for i, extra in enumerate(attempts):
                try:
                    proc = subprocess.Popen(
                        cmd,
                        cwd=str(DATA_DIR),
                        stdout=logf,
                        stderr=logf,
                        stdin=subprocess.DEVNULL,
                        env=env,
                        **extra,
                    )
                    break
                except OSError:
                    if i == len(attempts) - 1:
                        raise
    except OSError as exc:
        logger.error("💥 Could not start API server: %s", exc)
        return None

    # Reap the child so it never becomes a zombie.
    def _reap(p: subprocess.Popen = proc) -> None:
        try:
            while p.poll() is None:
                time.sleep(1.0)
            if p.returncode:
                logger.warning("   API server process exited with code %s "
                               "(see %s)", p.returncode, AUTOSTART_LOG)
        except Exception:
            pass

    threading.Thread(target=_reap, daemon=True).start()

    time.sleep(0.3)
    if proc.poll() is None:
        _write_pidfile(proc.pid)
        logger.info("   pid=%s · log=%s", proc.pid, AUTOSTART_LOG)
    else:
        logger.warning("   API server exited immediately (code %s) — see %s",
                       proc.returncode, AUTOSTART_LOG)
        _clear_pidfile()

    return proc


def ensure_api_server(base_url: str, timeout: float, autostart: bool) -> bool:
    """Block until /health answers, starting the API server first if needed."""
    base_url = api_base_url(base_url)

    if is_api_healthy(base_url):
        logger.info("✅ Kraken API server already running at %s", base_url)
        _write_pidfile(_find_api_pid() or 0)
        return True

    if not autostart:
        logger.warning("⚠️  Kraken API server not reachable at %s and "
                       "--no-autostart was given", base_url)
        return False

    if os.environ.get("KRAKEN_NO_AUTOSTART") == "1":
        logger.warning("⚠️  KRAKEN_NO_AUTOSTART=1 set — not starting API server")
        return False

    host, port = _split_base_url(base_url)
    if _port_is_open(host, port):
        logger.warning("⚠️  Port %s:%s is already owned but /health did not "
                       "answer in time — waiting anyway", host, port)
    else:
        start_api_server(base_url)

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if is_api_healthy(base_url):
            logger.info("✅ Kraken API server is healthy at %s", base_url)
            return True
        time.sleep(1.0)

    logger.error("💥 Kraken API server did not become healthy within %.0fs "
                 "(see %s)", timeout, AUTOSTART_LOG)
    return False


def _find_api_pid() -> int | None:
    """Find the pid of the process actually listening on the API port."""
    pid = _read_pidfile()
    if pid and _pid_is_alive(pid):
        return pid
    try:
        import psutil
        port = _split_base_url(api_base_url(DEFAULT_SERVER))[1]
        for c in psutil.net_connections(kind="tcp"):
            if c.laddr and c.laddr.port == port and c.status == psutil.CONN_LISTEN and c.pid:
                return c.pid
    except Exception:
        pass
    if IS_WIN:
        return None
    # Fallback: scan ss output
    try:
        import subprocess as _sp
        out = _sp.check_output(["ss", "-ltnp", f"sport = :{_split_base_url(api_base_url(DEFAULT_SERVER))[1]}"],
                               text=True, timeout=3)
        for line in out.splitlines():
            for token in line.split():
                if token.startswith("pid="):
                    return int(token[4:])
    except Exception:
        pass
    return None


# ─────────────────────────────────────────────────────────────────────────────
# 3. Watchdog — keeps the API server alive while MCP serves
# ─────────────────────────────────────────────────────────────────────────────

def _watchdog_loop(base_url: str, stop_event: threading.Event) -> None:
    """Background thread: if the API server dies, restart it."""
    backoff = 1.0
    while not stop_event.is_set():
        stop_event.wait(WATCHDOG_INTERVAL)
        if stop_event.is_set():
            break

        if is_api_healthy(base_url):
            backoff = 1.0
            _write_pidfile(_find_api_pid() or 0)
            continue

        # Not healthy. Only try to start if the port is free.
        host, port = _split_base_url(base_url)
        if _port_is_open(host, port):
            # Something owns the port but isn't healthy — could be starting up.
            # Wait a cycle before retrying.
            continue

        logger.warning("⚠️  API server not healthy — attempting restart "
                       "(backoff %.0fs)", backoff)
        start_api_server(base_url)

        # Wait for it to become healthy, with backoff.
        deadline = time.monotonic() + min(backoff * 5, 30)
        while time.monotonic() < deadline and not stop_event.is_set():
            if is_api_healthy(base_url):
                logger.info("✅ API server restarted and healthy at %s",
                            base_url)
                backoff = 1.0
                break
            stop_event.wait(1.0)
        else:
            backoff = min(backoff * 2, 60)
            logger.warning("⚠️  API server restart not yet healthy, "
                           "next attempt in %.0fs", backoff)


# ─────────────────────────────────────────────────────────────────────────────
# 4. Entry point
# ─────────────────────────────────────────────────────────────────────────────

OWN_BARE_FLAGS = {"--no-autostart", "--autostart-only"}
OWN_VALUE_FLAGS = {"--autostart-timeout"}
SHARED_FLAGS = {"--server", "--timeout", "--debug"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kraken_mcp_server.py",
        description="Kraken AI MCP server (stdio) — launches the API server on demand.",
    )
    parser.add_argument("--server", default=DEFAULT_SERVER,
                        help=f"Kraken API server URL (default: {DEFAULT_SERVER})")
    parser.add_argument("--timeout", type=int, default=None,
                        help="Per-request timeout forwarded to kraken_mcp.py")
    parser.add_argument("--debug", action="store_true",
                        help="Enable debug logging")
    parser.add_argument("--no-autostart", action="store_true",
                        help="Never spawn kraken_server.py; fail if /health is down")
    parser.add_argument("--autostart-timeout", type=float, default=AUTOSTART_TIMEOUT,
                        help=f"Seconds to wait for /health (default: {AUTOSTART_TIMEOUT:.0f})")
    parser.add_argument("--autostart-only", action="store_true",
                        help="Bring the API server up, wait for health, then exit")
    return parser


def split_passthrough(argv: list[str]) -> list[str]:
    """Drop our own flags, keep everything else for kraken_mcp.py."""
    out: list[str] = []
    i = 0
    while i < len(argv):
        tok = argv[i]
        head, eq, _ = tok.partition("=")
        if head in OWN_BARE_FLAGS:
            i += 1
        elif head in OWN_VALUE_FLAGS:
            i += 1 if eq else min(2, len(argv) - i)
        else:
            out.append(tok)
            i += 1
    return out


def main() -> int:
    argv = sys.argv[1:]
    args = build_parser().parse_args()

    ensure_venv_interpreter()

    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)

    passthrough = split_passthrough(argv)
    shared = {a.partition("=")[0] if a.startswith("--") else ""
              for a in passthrough}
    shared.discard("")
    if "--server" not in shared:
        passthrough.extend(["--server", args.server])
    if args.timeout is not None and "--timeout" not in shared:
        passthrough.extend(["--timeout", str(args.timeout)])
    if args.debug and "--debug" not in shared:
        passthrough.append("--debug")

    sys.argv = [str(MCP_SCRIPT), *passthrough]

    healthy = ensure_api_server(args.server, args.autostart_timeout,
                                autostart=not args.no_autostart)

    if args.autostart_only:
        print(f"{'OK' if healthy else 'FAILED'}: {api_base_url(args.server)}")
        return 0 if healthy else 1

    if not healthy:
        logger.warning("⚠️  Serving MCP anyway — tool calls will report the "
                       "API server as down. The watchdog will keep trying to "
                       "restart it automatically.")

    if not MCP_SCRIPT.exists():
        logger.error("💥 %s not found", MCP_SCRIPT)
        return 1

    # ── Start watchdog before blocking on MCP stdio ────────────────────────
    stop_event = threading.Event()
    watchdog = threading.Thread(target=_watchdog_loop,
                                args=(api_base_url(args.server), stop_event),
                                daemon=True, name="kraken-watchdog")
    watchdog.start()

    # Hand over to the real MCP implementation (never returns).
    sys.path.insert(0, str(PROJECT_DIR))
    import kraken_mcp  # noqa: E402
    try:
        kraken_mcp.main()
    finally:
        stop_event.set()
        watchdog.join(timeout=2.0)

    return 0


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
