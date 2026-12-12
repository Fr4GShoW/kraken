#!/usr/bin/env python3
"""
kraken — Kraken AI command line (Linux + Windows)

  kraken gui              open the control panel window
  kraken status           server, autostart and AI clients at a glance
  kraken start|stop|restart
  kraken doctor           check everything and print fixes
  kraken terminal         prompt terminal (send prompts to your AI agent)
  kraken logs [n]         show the server log

  kraken tools            security tools: which are installed / missing
  kraken tools install [name ...|--all]   install missing tools (apt/winget/pip/GitHub)
  kraken clients [status|detect|install|remove] [--only a,b]
  kraken vscode [setup|status|bridge]   VS Code + Copilot Chat (Anthropic/OpenAI/Gemini
                          models) + Kraken Bridge button for terminal bridged mode
  kraken autostart on|off|status

  kraken install [--vscode]  full setup: deps, launcher, AI clients, autostart, start
  kraken setup [--force]  (re)install Python dependencies
  kraken update           git pull + setup + re-register clients
  kraken uninstall [-y]   remove everything except the folder itself

  kraken mcp              run the MCP server on stdio (what AI clients launch)
  kraken mcp-check        MCP handshake + tools/list smoke test
  kraken path | version | help
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import clients as cl  # noqa: E402
import core  # noqa: E402

# ── output ──────────────────────────────────────────────────────────────────
if core.IS_WIN:
    os.system("")  # enable ANSI escape processing in Windows consoles
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass
COLOR = bool(sys.stdout and sys.stdout.isatty()) and not os.environ.get("NO_COLOR")


def c(code: str) -> str:
    return f"\033[{code}m" if COLOR else ""


R, B, DIM, GRN, RED, YL, CYN, TEAL = (c("0"), c("1"), c("2"), c("32"), c("31"), c("33"),
                                      c("36"), c("38;5;43"))

BANNER = r"""
   ██╗  ██╗██████╗  █████╗ ██╗  ██╗███████╗███╗   ██╗
   ██║ ██╔╝██╔══██╗██╔══██╗██║ ██╔╝██╔════╝████╗  ██║
   █████╔╝ ██████╔╝███████║█████╔╝ █████╗  ██╔██╗ ██║
   ██╔═██╗ ██╔══██╗██╔══██║██╔═██╗ ██╔══╝  ██║╚██╗██║
   ██║  ██╗██║  ██║██║  ██║██║  ██╗███████╗██║ ╚████║
   ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚══════╝╚═╝  ╚═══╝"""


def banner(sub: str = "") -> None:
    print(f"{TEAL}{B}{BANNER}{R}")
    print(f"   {DIM}{sub or f'AI security automation · MCP server · v{core.version()}'}{R}\n")


def say(msg: str) -> None:
    """Colourise the ✔ / ! / ✘ / → prefixes used by core."""
    for sym, col in (("✔", GRN), ("!", YL), ("✘", RED), ("→", CYN), ("•", DIM)):
        if msg.startswith(sym):
            msg = f"{col}{sym}{R}{msg[len(sym):]}"
            break
    print("  " + msg)


def die(msg: str, code: int = 1) -> int:
    print(f"{RED}✘ {msg}{R}", file=sys.stderr)
    return code


# ── commands ────────────────────────────────────────────────────────────────
def server_line() -> bool:
    h = core.health()
    if h is not None:
        info = f"v{h.get('version', '?')} · {h.get('total_tools_available', '?')} tools"
        say(f"✔ API server     {GRN}online{R}  {core.URL}  {DIM}{info}{R}")
        return True
    say(f"✘ API server     {RED}offline{R} {core.URL}  {DIM}(kraken start){R}")
    return False


def autostart_line() -> None:
    st = core.autostart_state()
    label = {"systemd": f"systemd user service {core.UNIT}",
             "desktop": "desktop autostart entry",
             "registry": "Windows sign-in (registry Run key)"}.get(st)
    if label:
        say(f"✔ Autostart      {GRN}on{R}  {DIM}{label}{R}")
    else:
        say(f"! Autostart      off  {DIM}(kraken autostart on){R}")


def clients_table() -> bool:
    all_ok = True
    for client in cl.CLIENTS:
        if not client.detect():
            continue
        try:
            reg = client.has(client, core.MCP_NAME)
        except Exception:  # noqa: BLE001
            reg = False
        all_ok &= reg
        mark = f"{GRN}connected{R}" if reg else f"{YL}not connected{R}"
        print(f"    {client.label:<20} {mark}")
    return all_ok


def cmd_status(_a) -> int:
    banner()
    up = server_line()
    autostart_line()
    print(f"\n  {B}AI clients{R} {DIM}(MCP server id: {core.MCP_NAME}){R}")
    clients_table()
    return 0 if up else 1


def cmd_start(a) -> int:
    try:
        core.start(log=(lambda _m: None) if a.quiet else say)
        return 0
    except RuntimeError as e:
        return die(str(e))


def cmd_stop(_a) -> int:
    core.stop(log=say)
    return 0


def cmd_restart(_a) -> int:
    try:
        core.restart(log=say)
        return 0
    except RuntimeError as e:
        return die(str(e))


def cmd_doctor(_a) -> int:
    banner()
    issues = 0
    print(f"  {B}System{R}")
    say(f"✔ Python         {sys.version.split()[0]}  {DIM}{sys.executable}{R}")
    if core.env_ready():
        say(f"✔ Python env     {core.VENV}")
    else:
        say("✘ Python env     missing or broken — run: kraken setup")
        issues += 1
    if not core.IS_WIN:
        on_path = str(core.HOME / ".local/bin") in os.environ.get("PATH", "").split(os.pathsep)
        say("✔ PATH           ~/.local/bin" if on_path else
            '! ~/.local/bin not on PATH — add: export PATH="$HOME/.local/bin:$PATH"')
    print(f"\n  {B}Server{R}")
    if not server_line():
        issues += 1
        if core.port_open() and not core.server_pid():
            say(f"! port {core.PORT} is used by another program — set KRAKEN_PORT or free it")
    autostart_line()
    print(f"\n  {B}AI clients{R}")
    if not clients_table():
        say("! fix with: kraken clients install")
    print()
    print(f"  {GRN}{B}All good.{R}" if not issues else f"  {YL}{B}{issues} problem(s) found.{R}")
    return 1 if issues else 0


def cmd_setup(a) -> int:
    try:
        core.setup(log=say, force=a.force)
        return 0
    except RuntimeError as e:
        return die(str(e))


def register_clients(only: str | None, log=say) -> int:
    if not core.VENV_PY.exists():
        log("✘ Python environment missing — run: kraken setup")
        return 1
    spec = core.mcp_spec()
    found = [x for x in cl.select(only) if x.detect()]
    if not found:
        log("! no supported AI tool detected — install one, then run: kraken clients install")
        return 0
    fails = 0
    for x in found:
        try:
            where = x.add(x, spec, False)
            log(f"✔ {x.label:<20} {DIM}{where}{R}")
        except cl.ParseError as e:
            fails += 1
            log(f"✘ {x.label:<20} config is not valid JSON — left untouched ({e})")
        except Exception as e:  # noqa: BLE001
            fails += 1
            log(f"✘ {x.label:<20} {e}")
    log(f"{DIM}• Restart your AI tools once to load it.{R}")
    return 1 if fails == len(found) else 0


def unregister_clients(only: str | None, log=say) -> None:
    for x in cl.select(only):
        for name in (core.MCP_NAME, *cl.LEGACY_NAMES):
            try:
                if x.remove(x, name, False):
                    log(f"✔ {x.label:<20} removed {name}")
            except Exception as e:  # noqa: BLE001
                log(f"✘ {x.label:<20} {e}")


def cmd_clients(a) -> int:
    sub = a.sub or "status"
    if sub == "status":
        clients_table()
    elif sub == "detect":
        for x in cl.select(a.only):
            print(f"    {x.label:<20} " + (f"{GRN}found{R}" if x.detect() else f"{DIM}not found{R}"))
    elif sub in ("install", "add", "connect"):
        return register_clients(a.only)
    elif sub in ("remove", "uninstall", "disconnect"):
        unregister_clients(a.only)
    else:
        return die("usage: kraken clients [status|detect|install|remove] [--only a,b]")
    return 0


def cmd_autostart(a) -> int:
    sub = a.sub or "status"
    if sub == "status":
        autostart_line()
        return 0
    if sub not in ("on", "off", "enable", "disable"):
        return die("usage: kraken autostart on|off|status")
    try:
        core.set_autostart(sub in ("on", "enable"), log=say)
        return 0
    except (RuntimeError, OSError) as e:
        return die(str(e))


def cmd_mcp(a) -> int:
    if not core.VENV_PY.exists():
        return die("Python environment missing — run: kraken setup")
    argv = [str(core.VENV_PY), str(core.MCP_SCRIPT), "--server", core.URL, *a.rest]
    if core.IS_WIN:
        return subprocess.call(argv)
    os.execv(argv[0], argv)
    return 0


def cmd_mcp_check(_a) -> int:
    say("→ MCP handshake probe…")
    r = core.mcp_check()
    if not r.ok:
        return die(f"MCP check failed: {r.error} — run: kraken doctor")
    say(f"  server  : {r.server}")
    say(f"  tools   : {r.tools}")
    say(f"  sample  : {', '.join(r.sample or [])}")
    say("✔ MCP OK")
    return 0


def cmd_logs(a) -> int:
    text = core.tail_log(a.n)
    if not text and core.unit_enabled():
        return subprocess.call(["journalctl", "--user", "-u", core.UNIT, "-n", str(a.n), "--no-pager"])
    print(text or f"(no log yet: {core.LOG_FILE})")
    return 0


def cmd_terminal(_a) -> int:
    bash = shutil.which("bash")
    script = core.ROOT / "terminal.sh"
    if not core.IS_WIN and bash and script.exists():
        env = dict(os.environ, KRAKEN_SERVER=core.URL)
        os.execve(bash, [bash, str(script)], env)
    # Portable prompt loop (Windows, or no bash)
    banner("Prompt terminal — prompts go to your AI agent via the kraken-ai MCP server")
    if not core.healthy():
        return die("server offline — run: kraken start")
    print(f"  {DIM}Type a prompt and press Enter. Commands: status, exit{R}\n")
    while True:
        try:
            text = input(f"{TEAL}kraken ❯{R} ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not text:
            continue
        if text in ("exit", "quit"):
            return 0
        try:
            if text == "status":
                s = core.queue_status()
                print(f"  session active: {s.get('session_active')} · pending: {s.get('prompts_pending')}")
                continue
            r = core.submit_prompt(text)
            say(f"✔ sent {DIM}[{str(r.get('prompt_id', '?'))[:12]}] — answer appears in your AI tool{R}")
        except OSError as e:
            say(f"✘ {e}")


def cmd_tools(a) -> int:
    import tools as tl
    sub = a.sub or "status"
    rows = tl.status()
    order = list(dict.fromkeys(t.group for t in tl.CATALOG))
    rows.sort(key=lambda r: order.index(r[0].group))
    if sub in ("status", "list"):
        group = None
        have = sum(1 for _, p in rows if p)
        print(f"\n  {B}Security tools{R}  {DIM}{have}/{len(rows)} installed{R}")
        for t, path in rows:
            if t.group != group:
                group = t.group
                print(f"\n  {CYN}{group}{R}")
            if path:
                mark = f"{GRN}✔ installed{R}"
            elif t.installable:
                mark = f"{YL}○ missing{R}  {DIM}kraken tools install {t.bins[0]}{R}"
            else:
                mark = f"{DIM}– {t.hint}{R}"
            print(f"    {t.name:<20} {mark}")
        print(f"\n  {DIM}Install everything available: kraken tools install --all{R}\n")
        return 0
    if sub != "install":
        return die("usage: kraken tools [status|install [name ...|--all]]")
    if a.all or not a.names:
        chosen = tl.recommended()
    else:
        want = {n.lower() for n in a.names}
        chosen = [t for t in tl.CATALOG
                  if t.name.lower() in want or any(b.lower() in want for b in t.bins)]
        unknown = want - {t.name.lower() for t in chosen} - {b.lower() for t in chosen for b in t.bins}
        if unknown:
            return die(f"unknown tool(s): {', '.join(sorted(unknown))} — see: kraken tools")
    ok, fail = tl.install(chosen, log=say)
    print(f"\n  {B}{ok} installed, {fail} failed/manual{R}")
    if ok and core.healthy():
        say("→ restarting the server so it sees the new tools…")
        try:
            core.restart(log=say)
        except RuntimeError as e:
            say(f"! {e}")
    return 0 if not fail else 1


def cmd_vscode(a) -> int:
    import vscode as vs
    sub = a.sub or "status"
    if sub == "setup":
        banner("VS Code setup · terminal bridged mode")
        return 0 if vs.setup(log=say) else 1
    if sub == "bridge":
        return 0 if vs.open_bridge(log=say) else 1
    if sub == "status":
        st = vs.status()
        yes = lambda b: f"{GRN}yes{R}" if b else f"{YL}no{R}"
        print(f"    VS Code              {st['vscode'] or f'{YL}not installed{R}'}")
        print(f"    Copilot Chat         {yes(st['copilot_chat'])}")
        print(f"    Kraken Bridge ext    {yes(st['bridge_extension'])}")
        print(f"    MCP servers          {', '.join(st['mcp_servers']) or '-'}")
        return 0
    return die("usage: kraken vscode [setup|status|bridge]")


def cmd_gui(_a) -> int:
    import gui
    return gui.main()


def cmd_install(a) -> int:
    banner(f"installer · {core.REPO}")
    total = 5
    def step(n, title):
        print(f"\n{CYN}[{n}/{total}]{R} {B}{title}{R}")
    try:
        step(1, "Setting up the Python environment")
        core.setup(log=say)
        step(2, "Installing the app launcher and 'kraken' command")
        core.install_launchers(log=say)
        step(3, "Connecting your AI tools")
        if a.no_clients:
            say("! skipped (--no-clients) — run later: kraken clients install")
        else:
            for x in cl.select(a.only):
                say(f"✔ {x.label} found" if x.detect() else f"• {x.label} not found")
            print()
            register_clients(a.only)
        if getattr(a, "vscode", False):
            import vscode as vs
            say("→ VS Code + Kraken Bridge (--vscode)")
            vs.setup(log=say)
        step(4, "Start at login")
        if a.no_autostart:
            say("! skipped (--no-autostart)")
        else:
            core.set_autostart(True, log=say)
        step(5, "Starting Kraken")
        core.start(log=say)
    except (RuntimeError, OSError) as e:
        return die(f"{e}\n  Run 'kraken doctor' for details.")
    where = "Start menu / desktop" if core.IS_WIN else "applications menu"
    print(f"\n{GRN}{B}  Kraken AI is installed.{R}\n")
    print(f"  Open {B}Kraken AI{R} from your {where}, or run:")
    print(f"    {B}kraken gui{R}        control panel")
    print(f"    {B}kraken status{R}     quick overview")
    print(f"    {B}kraken doctor{R}     diagnose problems\n")
    print(f"  {DIM}Restart your AI tools once so they load the '{core.MCP_NAME}' MCP server.{R}\n")
    return 0


def cmd_uninstall(a) -> int:
    print("This removes Kraken's autostart, AI-client registrations, launchers and command.")
    print(f"The folder itself ({core.REPO}) is kept.")
    if not a.yes:
        if input("Continue? [y/N] ").strip().lower() not in ("y", "yes"):
            print("aborted")
            return 1
    try:
        core.set_autostart(False, log=say)
    except (RuntimeError, OSError) as e:
        say(f"! {e}")
    core.stop(log=say)
    unregister_clients(None)
    core.remove_launchers(log=say)
    say(f"✔ Kraken uninstalled. Delete {core.REPO} to remove the files too.")
    return 0


def cmd_update(_a) -> int:
    if not (core.REPO / ".git").exists():
        return die("not a git checkout — download the new release and run the installer")
    if subprocess.call(["git", "-C", str(core.REPO), "pull", "--ff-only"]) != 0:
        return die("git pull failed (local changes?)")
    try:
        core.setup(log=say)
    except RuntimeError as e:
        return die(str(e))
    register_clients(None)
    if core.autostart_state():
        core.set_autostart(True, log=say)
    core.restart(log=say)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="kraken", add_help=False)
    sp = p.add_subparsers(dest="cmd")
    s = sp.add_parser("start", aliases=["up"]); s.add_argument("--quiet", action="store_true")
    sp.add_parser("stop", aliases=["down"]); sp.add_parser("restart")
    sp.add_parser("status", aliases=["st"]); sp.add_parser("doctor")
    s = sp.add_parser("setup"); s.add_argument("--force", action="store_true")
    for name in ("clients", "client"):
        s = sp.add_parser(name); s.add_argument("sub", nargs="?"); s.add_argument("--only")
    s = sp.add_parser("autostart"); s.add_argument("sub", nargs="?")
    s = sp.add_parser("vscode", aliases=["code"]); s.add_argument("sub", nargs="?")
    s = sp.add_parser("tools"); s.add_argument("sub", nargs="?"); s.add_argument("names", nargs="*")
    s.add_argument("--all", action="store_true")
    s = sp.add_parser("mcp"); s.add_argument("rest", nargs=argparse.REMAINDER)
    sp.add_parser("mcp-check", aliases=["check"])
    s = sp.add_parser("logs", aliases=["log"]); s.add_argument("n", nargs="?", type=int, default=80)
    sp.add_parser("terminal", aliases=["term"]); sp.add_parser("gui")
    s = sp.add_parser("install")
    s.add_argument("--only"); s.add_argument("--no-clients", action="store_true")
    s.add_argument("--no-autostart", action="store_true"); s.add_argument("-y", "--yes", action="store_true")
    s.add_argument("--vscode", action="store_true", help="also set up VS Code + Kraken Bridge")
    s = sp.add_parser("uninstall"); s.add_argument("-y", "--yes", action="store_true")
    sp.add_parser("update", aliases=["upgrade"])
    sp.add_parser("path"); sp.add_parser("version"); sp.add_parser("help")
    a = p.parse_args(argv)

    cmd = {"up": "start", "down": "stop", "st": "status", "client": "clients",
           "check": "mcp-check", "code": "vscode", "log": "logs", "term": "terminal",
           "upgrade": "update"}.get(a.cmd, a.cmd)
    if cmd is None:
        cmd = "help"
    if cmd == "help":
        banner()
        print("\n".join("  " + line for line in __doc__.strip().splitlines()[2:]))
        return 0
    if cmd == "path":
        print(core.ROOT)
        return 0
    if cmd == "version":
        print(f"Kraken AI v{core.version()}")
        return 0
    return {
        "start": cmd_start, "stop": cmd_stop, "restart": cmd_restart, "status": cmd_status,
        "doctor": cmd_doctor, "setup": cmd_setup, "clients": cmd_clients,
        "autostart": cmd_autostart, "vscode": cmd_vscode, "tools": cmd_tools, "mcp": cmd_mcp, "mcp-check": cmd_mcp_check,
        "logs": cmd_logs, "terminal": cmd_terminal, "gui": cmd_gui, "install": cmd_install,
        "uninstall": cmd_uninstall, "update": cmd_update,
    }[cmd](a)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
