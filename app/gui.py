#!/usr/bin/env python3
"""
Kraken AI — control panel (Tkinter, Linux + Windows)

Dashboard · Tools · AI Clients · Prompt · Logs · Settings
All slow work runs on background threads; the UI never freezes.
"""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from tkinter import font as tkfont
from tkinter import messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import clients as cl  # noqa: E402
import core  # noqa: E402
import tools as tl  # noqa: E402

# ── palette ─────────────────────────────────────────────────────────────────
BG = "#0a1214"
SIDEBAR = "#0d1a1d"
CARD = "#112226"
CARD_HI = "#162d32"
BORDER = "#1f3b41"
TEXT = "#e4f2ef"
MUTED = "#87a5a1"
ACCENT = "#2dd4bf"
ACCENT_DK = "#0f766e"
GREEN = "#34d399"
RED = "#f87171"
AMBER = "#fbbf24"
REPO_URL = "https://github.com/Fr4GShoW/kraken"


def pick_font(root: tk.Tk) -> str:
    fams = set(tkfont.families(root))
    for f in ("Segoe UI", "Inter", "Cantarell", "Ubuntu", "Noto Sans", "DejaVu Sans"):
        if f in fams:
            return f
    return "TkDefaultFont"


def pick_mono(root: tk.Tk) -> str:
    fams = set(tkfont.families(root))
    for f in ("Cascadia Mono", "Consolas", "JetBrains Mono", "Fira Code", "DejaVu Sans Mono",
              "Liberation Mono"):
        if f in fams:
            return f
    return "TkFixedFont"


class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.q: queue.Queue = queue.Queue()
        self.busy = False
        self.health: dict | None = None
        root.title("Kraken AI")
        root.geometry("1040x680")
        root.minsize(900, 600)
        root.configure(bg=BG)
        self.F = pick_font(root)
        self.M = pick_mono(root)
        self._icons()
        self._style()
        self._layout()
        self.show("dashboard")
        root.after(100, self._drain)
        self.refresh()
        root.after(4000, self._tick)

    # ── setup ───────────────────────────────────────────────────────────────
    def _icons(self) -> None:
        self.logo = None
        try:
            img = tk.PhotoImage(file=str(core.ASSETS / "kraken-64.png"))
            self.logo = img
            self.root.iconphoto(True, tk.PhotoImage(file=str(core.ICON_PNG)))
        except tk.TclError:
            pass
        if core.IS_WIN:
            try:
                import ctypes
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Kraken.AI")
                self.root.iconbitmap(default=str(core.ICON_ICO))
            except Exception:  # noqa: BLE001
                pass

    def _style(self) -> None:
        st = ttk.Style(self.root)
        st.theme_use("clam")
        f = self.F
        st.configure(".", background=BG, foreground=TEXT, font=(f, 10), borderwidth=0)
        st.configure("Card.TFrame", background=CARD)
        st.configure("TFrame", background=BG)
        for name, bg, fg, hover in (("Accent", ACCENT, "#04201c", "#5eead4"),
                                    ("Ghost", CARD_HI, TEXT, BORDER),
                                    ("Danger", "#3b1518", RED, "#5a1d22")):
            st.configure(f"{name}.TButton", background=bg, foreground=fg, padding=(14, 8),
                         font=(f, 10, "bold"), borderwidth=0, focusthickness=0,
                         bordercolor=bg, lightcolor=bg, darkcolor=bg, relief="flat")
            st.map(f"{name}.TButton", background=[("disabled", CARD), ("active", hover)],
                   foreground=[("disabled", MUTED)])
        st.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=TEXT,
                     rowheight=30, font=(f, 10), borderwidth=0, bordercolor=CARD,
                     lightcolor=CARD, darkcolor=CARD)
        st.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        st.configure("Treeview.Heading", background=CARD_HI, foreground=MUTED,
                     font=(f, 9, "bold"), borderwidth=0, padding=6)
        st.map("Treeview", background=[("selected", ACCENT_DK)], foreground=[("selected", TEXT)])
        st.map("Treeview.Heading", background=[("active", BORDER)])
        st.configure("Vertical.TScrollbar", background=CARD_HI, troughcolor="#071012",
                     arrowcolor=MUTED, borderwidth=0, bordercolor="#071012",
                     lightcolor=CARD_HI, darkcolor=CARD_HI, gripcount=0, arrowsize=12)
        st.map("Vertical.TScrollbar", background=[("active", BORDER)])
        st.configure("TCheckbutton", background=CARD, foreground=TEXT, font=(f, 10))
        st.map("TCheckbutton", background=[("active", CARD)],
               indicatorcolor=[("selected", ACCENT), ("!selected", CARD_HI)])
        st.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=CARD_HI,
                     borderwidth=0, thickness=6)

    def L(self, parent, text="", size=10, weight="normal", color=TEXT, bg=None, **kw):
        return tk.Label(parent, text=text, font=(self.F, size, weight), fg=color,
                        bg=bg or parent["bg"], anchor="w", justify="left", **kw)

    def card(self, parent, **pack) -> tk.Frame:
        outer = tk.Frame(parent, bg=BORDER)
        inner = tk.Frame(outer, bg=CARD, padx=18, pady=14)
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        if pack:
            outer.pack(**pack)
        inner.outer = outer  # type: ignore[attr-defined]
        return inner

    def _layout(self) -> None:
        side = tk.Frame(self.root, bg=SIDEBAR, width=210)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        head = tk.Frame(side, bg=SIDEBAR, pady=18)
        head.pack(fill="x")
        if self.logo:
            tk.Label(head, image=self.logo, bg=SIDEBAR).pack()
        self.L(head, "Kraken AI", 15, "bold", bg=SIDEBAR).pack(pady=(8, 0))
        self.L(head, f"v{core.version()}", 9, color=MUTED, bg=SIDEBAR).pack()

        self.nav: dict[str, tk.Label] = {}
        for key, label in (("dashboard", "◉   Dashboard"), ("tools", "⚒   Tools"),
                           ("clients", "⇄   AI Clients"), ("prompt", "✎   Prompt"),
                           ("logs", "≡   Logs"), ("settings", "⚙   Settings")):
            b = tk.Label(side, text=label, font=(self.F, 11), fg=MUTED, bg=SIDEBAR,
                         anchor="w", padx=22, pady=10, cursor="hand2")
            b.pack(fill="x")
            b.bind("<Button-1>", lambda _e, k=key: self.show(k))
            b.bind("<Enter>", lambda _e, w=b: w.configure(fg=TEXT) if w is not self._active_nav() else None)
            b.bind("<Leave>", lambda _e, w=b: w.configure(fg=MUTED) if w is not self._active_nav() else None)
            self.nav[key] = b

        foot = tk.Frame(side, bg=SIDEBAR, pady=14, padx=18)
        foot.pack(side="bottom", fill="x")
        self.side_dot = tk.Label(foot, text="●", fg=MUTED, bg=SIDEBAR, font=(self.F, 11))
        self.side_dot.pack(side="left")
        self.side_status = self.L(foot, "checking…", 10, color=MUTED, bg=SIDEBAR)
        self.side_status.pack(side="left", padx=6)

        self.main = tk.Frame(self.root, bg=BG, padx=26, pady=22)
        self.main.pack(side="left", fill="both", expand=True)
        self.pages: dict[str, tk.Frame] = {}
        for key in self.nav:
            fr = tk.Frame(self.main, bg=BG)
            self.pages[key] = fr
            getattr(self, f"_page_{key}")(fr)
        self.current = ""

    def _active_nav(self):
        return self.nav.get(self.current)

    def show(self, key: str) -> None:
        for k, fr in self.pages.items():
            fr.pack_forget()
            self.nav[k].configure(bg=SIDEBAR, fg=MUTED, font=(self.F, 11))
        self.pages[key].pack(fill="both", expand=True)
        self.nav[key].configure(bg=CARD, fg=ACCENT, font=(self.F, 11, "bold"))
        self.current = key
        if key == "tools":
            self.refresh_tools()
        elif key == "clients":
            self.refresh_clients()
        elif key == "logs":
            self.refresh_logs()

    def header(self, parent, title: str, sub: str) -> None:
        self.L(parent, title, 20, "bold").pack(anchor="w")
        self.L(parent, sub, 10, color=MUTED, wraplength=760).pack(anchor="w", pady=(2, 16))

    # ── background work ─────────────────────────────────────────────────────
    def log(self, msg: str) -> None:
        self.q.put(("log", msg))

    def ui(self, fn, *args, **kwargs) -> None:
        """Run fn(*args, **kwargs) on the Tk thread (Tk is not thread-safe)."""
        self.q.put(("call", (fn, args, kwargs)))

    def work(self, label: str, fn, done=None) -> None:
        if self.busy:
            messagebox.showinfo("Kraken AI", "Please wait — another task is running.")
            return
        self.busy = True
        self._set_busy(label)

        def runner():
            err = None
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                err = e
                self.log(f"✘ {e}")
            self.ui(self._done, err, done)

        threading.Thread(target=runner, daemon=True).start()

    def _done(self, err, done) -> None:
        self.busy = False
        self._set_busy("")
        self.refresh()
        if done:
            done(err)

    def _set_busy(self, label: str) -> None:
        if label:
            self.activity_title.configure(text=f"{label}…", fg=ACCENT)
            self.progress.pack(fill="x", pady=(0, 8), before=self.activity)
            self.progress.start(12)
        else:
            self.progress.stop()
            self.progress.pack_forget()
            self.activity_title.configure(text="Activity", fg=MUTED)

    def _drain(self) -> None:
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "log":
                    for box in (self.activity, getattr(self, "tools_log", None)):
                        if box is None:
                            continue
                        box.configure(state="normal")
                        box.insert("end", payload + "\n")
                        box.see("end")
                        box.configure(state="disabled")
                else:
                    fn, args, kwargs = payload
                    fn(*args, **kwargs)
        except queue.Empty:
            pass
        self.root.after(80, self._drain)

    def _tick(self) -> None:
        if not self.busy:
            self.refresh()
        if self.current == "logs" and self.auto_logs.get():
            self.refresh_logs()
        self.root.after(4000, self._tick)

    # ── status refresh ──────────────────────────────────────────────────────
    def refresh(self) -> None:
        def probe():
            h = core.health()
            ready = core.VENV_PY.exists()
            auto = core.autostart_state()
            conn = tot = 0
            for c in cl.CLIENTS:
                try:
                    if c.detect():
                        tot += 1
                        conn += bool(c.has(c, core.MCP_NAME))
                except Exception:  # noqa: BLE001
                    pass
            self.ui(self._render_status, h, ready, auto, conn, tot)
        threading.Thread(target=probe, daemon=True).start()

    def _render_status(self, h, ready, auto, conn, tot) -> None:
        self.health = h
        online = h is not None
        col, word = (GREEN, "Online") if online else (RED, "Offline")
        self.dot.configure(fg=col)
        self.state_lbl.configure(text=word)
        self.side_dot.configure(fg=col)
        self.side_status.configure(text=f"Server {word.lower()}")
        if online:
            self.detail_lbl.configure(text=f"{core.URL}  ·  v{h.get('version', '?')}\n"
                                           f"{h.get('total_tools_available', '?')} tools available")
        else:
            self.detail_lbl.configure(text=f"{core.URL}   ·   not running")
        self.btn_start.state(["disabled"] if online or not ready else ["!disabled"])
        self.btn_stop.state(["!disabled"] if online else ["disabled"])
        self.btn_restart.state(["!disabled"] if online else ["disabled"])
        self.stat_clients.configure(text=f"{conn} / {tot}" if tot else "none found")
        self.stat_auto.configure(text="On" if auto else "Off", fg=GREEN if auto else AMBER)
        self.auto_var.set(bool(auto))
        if online:
            ts = h.get("tools_status") or {}
            have = sum(1 for v in ts.values() if v)
            self.stat_tools.configure(text=f"{have} / {len(ts)}" if ts else "—")
        if ready:
            self.setup_card.outer.pack_forget()
        else:
            self.setup_card.outer.pack(fill="x", pady=(0, 14), before=self.status_card.outer)

    # ── pages ───────────────────────────────────────────────────────────────
    def _page_dashboard(self, p: tk.Frame) -> None:
        self.header(p, "Dashboard", "Your Kraken MCP server and the AI tools using it.")

        sc = self.card(p)
        self.setup_card = sc
        sc.configure(bg="#13291f")
        self.L(sc, "Finish setting up Kraken", 13, "bold", bg="#13291f").pack(anchor="w")
        self.L(sc, "Installs the Python environment, connects your AI tools, turns on start-at-"
                   "login and starts the server. Takes a few minutes the first time.", 10,
               color=MUTED, bg="#13291f", wraplength=700).pack(anchor="w", pady=(4, 10))
        ttk.Button(sc, text="Set up Kraken now", style="Accent.TButton",
                   command=self.full_setup).pack(anchor="w")

        st = self.card(p, fill="x", pady=(0, 14))
        self.status_card = st
        row = tk.Frame(st, bg=CARD)
        row.pack(fill="x")
        self.dot = tk.Label(row, text="●", font=(self.F, 26), fg=MUTED, bg=CARD)
        self.dot.pack(side="left", padx=(0, 12))
        btns = tk.Frame(row, bg=CARD)
        btns.pack(side="right")
        txt = tk.Frame(row, bg=CARD)
        txt.pack(side="left", fill="x", expand=True)
        self.state_lbl = self.L(txt, "Checking…", 18, "bold")
        self.state_lbl.pack(anchor="w")
        self.detail_lbl = self.L(txt, core.URL, 10, color=MUTED, wraplength=360)
        self.detail_lbl.pack(anchor="w")
        self.btn_start = ttk.Button(btns, text="Start", style="Accent.TButton",
                                    command=lambda: self.work("Starting server", lambda: core.start(self.log)))
        self.btn_restart = ttk.Button(btns, text="Restart", style="Ghost.TButton",
                                      command=lambda: self.work("Restarting server", lambda: core.restart(self.log)))
        self.btn_stop = ttk.Button(btns, text="Stop", style="Danger.TButton",
                                   command=lambda: self.work("Stopping server", lambda: core.stop(self.log)))
        for b in (self.btn_start, self.btn_restart, self.btn_stop):
            b.pack(side="left", padx=4)

        stats = tk.Frame(p, bg=BG)
        stats.pack(fill="x", pady=(0, 14))
        self.stat_clients = self._stat(stats, "AI tools connected", "—", "clients")
        self.stat_tools = self._stat(stats, "Security tools found", "—", "tools")
        self.stat_auto = self._stat(stats, "Start at login", "—", "settings")
        mc = self.card(stats, side="left", fill="both", expand=True)
        self.L(mc, "MCP self-test", 9, "bold", color=MUTED).pack(anchor="w")
        self.mcp_lbl = self.L(mc, "not run yet", 13, "bold")
        self.mcp_lbl.pack(anchor="w", pady=(4, 6))
        ttk.Button(mc, text="Run test", style="Ghost.TButton", command=self.mcp_test).pack(anchor="w")

        act = self.card(p, fill="both", expand=True)
        self.activity_title = self.L(act, "Activity", 9, "bold", color=MUTED)
        self.activity_title.pack(anchor="w", pady=(0, 6))
        self.progress = ttk.Progressbar(act, mode="indeterminate", style="Horizontal.TProgressbar")
        self.activity = self._textbox(act, height=8)

    def _stat(self, parent, title, value, page) -> tk.Label:
        c = self.card(parent, side="left", fill="both", expand=True, padx=(0, 10))
        self.L(c, title, 9, "bold", color=MUTED).pack(anchor="w")
        v = self.L(c, value, 18, "bold")
        v.pack(anchor="w", pady=(4, 0))
        link = self.L(c, "Open →", 9, color=ACCENT, cursor="hand2")
        link.pack(anchor="w", pady=(4, 0))
        link.bind("<Button-1>", lambda _e: self.show(page))
        return v

    def _textbox(self, parent, height=10) -> tk.Text:
        fr = tk.Frame(parent, bg=CARD)
        fr.pack(fill="both", expand=True)
        t = tk.Text(fr, height=height, bg="#071012", fg="#bfe3dc", insertbackground=TEXT,
                    font=(self.M, 9), relief="flat", padx=10, pady=8, wrap="word",
                    highlightthickness=0, state="disabled")
        sb = ttk.Scrollbar(fr, command=t.yview, style="Vertical.TScrollbar")
        t.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        return t

    def _tree(self, parent, cols: list[tuple[str, str, int]]) -> ttk.Treeview:
        fr = tk.Frame(parent, bg=CARD)
        fr.pack(fill="both", expand=True)
        tv = ttk.Treeview(fr, columns=[c[0] for c in cols], show="headings", selectmode="extended")
        for key, title, width in cols:
            tv.heading(key, text=title, anchor="w")
            tv.column(key, width=width, anchor="w", stretch=key == cols[-1][0])
        sb = ttk.Scrollbar(fr, command=tv.yview, style="Vertical.TScrollbar")
        tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tv.pack(side="left", fill="both", expand=True)
        tv.tag_configure("ok", foreground=GREEN)
        tv.tag_configure("missing", foreground=AMBER)
        tv.tag_configure("manual", foreground=MUTED)
        tv.tag_configure("group", foreground=ACCENT, font=(self.F, 9, "bold"))
        return tv

    def _page_tools(self, p: tk.Frame) -> None:
        self.header(p, "Security tools",
                    "Programs the Kraken server drives. Missing ones can be installed for you"
                    + (" (winget, GitHub releases, pip)." if core.IS_WIN else " (apt, GitHub releases, pip)."))
        bar = tk.Frame(p, bg=BG)
        bar.pack(fill="x", pady=(0, 10))
        ttk.Button(bar, text="Install all missing", style="Accent.TButton",
                   command=lambda: self.install_tools(all_=True)).pack(side="left")
        ttk.Button(bar, text="Install selected", style="Ghost.TButton",
                   command=lambda: self.install_tools(all_=False)).pack(side="left", padx=8)
        ttk.Button(bar, text="Refresh", style="Ghost.TButton",
                   command=self.refresh_tools).pack(side="left")
        self.tools_summary = self.L(bar, "", 10, color=MUTED)
        self.tools_summary.pack(side="right")
        c = self.card(p, fill="both", expand=True)
        self.tools_tv = self._tree(c, [("name", "Tool", 190), ("state", "Status", 130),
                                       ("desc", "What it does", 400)])
        if core.IS_WIN:
            hint = self.L(p, "Some tools only exist for Linux. For the full Kali toolset on Windows, run "
                             "'wsl --install -d kali-linux' and install Kraken inside it.",
                          9, color=MUTED, wraplength=760)
            hint.pack(anchor="w", pady=(8, 0))
        lc = self.card(p, fill="x", pady=(10, 0))
        self.tools_log = self._textbox(lc, height=5)

    def refresh_tools(self) -> None:
        def probe():
            rows = tl.status()
            self.ui(self._render_tools, rows)
        threading.Thread(target=probe, daemon=True).start()

    def _render_tools(self, rows) -> None:
        tv = self.tools_tv
        tv.delete(*tv.get_children())
        self._tool_rows = {}
        order = list(dict.fromkeys(t.group for t in tl.CATALOG))
        have = 0
        for g in order:
            tv.insert("", "end", values=(g.upper(), "", ""), tags=("group",))
            for t, path in rows:
                if t.group != g:
                    continue
                if path:
                    have += 1
                    state, tag = "✔ installed", "ok"
                elif t.installable:
                    state, tag = "○ missing", "missing"
                else:
                    state, tag = "– manual", "manual"
                desc = t.desc if t.installable or path else f"{t.desc}  ·  {t.hint}"
                iid = tv.insert("", "end", values=(f"   {t.name}", state, desc), tags=(tag,))
                self._tool_rows[iid] = t
        self.tools_summary.configure(text=f"{have} of {len(rows)} installed")

    def install_tools(self, all_: bool) -> None:
        if not core.VENV_PY.exists():
            messagebox.showwarning("Kraken AI", "Finish setup first (Dashboard → Set up Kraken now).")
            return
        if all_:
            chosen = tl.recommended()
        else:
            chosen = [self._tool_rows[i] for i in self.tools_tv.selection() if i in self._tool_rows]
            if not chosen:
                messagebox.showinfo("Kraken AI", "Select one or more tools in the list first.")
                return
        if not core.IS_WIN and any(t.methods() and t.methods()[0][0] == "apt" for t in chosen
                                   if not tl.installed(t)):
            self.log("• apt needs administrator rights — enter your password in the prompt")

        def job():
            ok, fail = tl.install(chosen, log=self.log, gui=True)
            self.log(f"✔ done — {ok} installed, {fail} failed or manual")
            if ok and core.healthy():
                self.log("→ restarting server so it sees the new tools…")
                core.restart(self.log)

        self.work("Installing tools", job, done=lambda _e: self.refresh_tools())

    def _page_clients(self, p: tk.Frame) -> None:
        self.header(p, "AI clients",
                    f"Kraken registers itself as the MCP server '{core.MCP_NAME}' in each AI tool, "
                    "so it loads every time the tool starts.")
        bar = tk.Frame(p, bg=BG)
        bar.pack(fill="x", pady=(0, 10))
        ttk.Button(bar, text="Connect all detected", style="Accent.TButton",
                   command=lambda: self.clients_action(True, None)).pack(side="left")
        ttk.Button(bar, text="Connect selected", style="Ghost.TButton",
                   command=lambda: self.clients_action(True, self._selected_clients())).pack(side="left", padx=8)
        ttk.Button(bar, text="Disconnect selected", style="Danger.TButton",
                   command=lambda: self.clients_action(False, self._selected_clients())).pack(side="left")
        ttk.Button(bar, text="Open VS Code Bridge", style="Ghost.TButton",
                   command=self.vscode_bridge).pack(side="right")
        ttk.Button(bar, text="Set up VS Code + Bridge", style="Accent.TButton",
                   command=self.vscode_setup).pack(side="right", padx=8)
        c = self.card(p, fill="both", expand=True)
        self.clients_tv = self._tree(c, [("name", "AI tool", 200), ("found", "Installed", 120),
                                         ("state", "Kraken", 140), ("where", "Config", 360)])
        self.L(p, "Restart an AI tool after connecting it. Every config file is backed up "
                  "to <file>.kraken.bak before the first change.", 9, color=MUTED).pack(anchor="w", pady=(8, 0))

    def vscode_setup(self) -> None:
        import vscode as vs
        self.log("• VS Code setup: VS Code, Copilot Chat (Anthropic/OpenAI/Gemini models), "
                 "Kraken Bridge button, MCP servers")
        if not vs.code_bin() and not core.IS_WIN:
            self.log("• installing VS Code needs administrator rights — enter your password in the prompt")
        self.work("Setting up VS Code", lambda: vs.setup(log=self.log, gui=True),
                  done=lambda _e: self.refresh_clients())

    def vscode_bridge(self) -> None:
        import vscode as vs
        vs.open_bridge(log=self.log)

    def _selected_clients(self) -> list:
        return [self._client_rows[i] for i in self.clients_tv.selection() if i in self._client_rows]

    def refresh_clients(self) -> None:
        def probe():
            rows = []
            for c in cl.CLIENTS:
                try:
                    found = c.detect()
                    reg = found and c.has(c, core.MCP_NAME)
                    where = ", ".join(str(x).replace(str(core.HOME), "~") for x in c.files())
                except Exception as e:  # noqa: BLE001
                    found, reg, where = False, False, str(e)
                rows.append((c, found, reg, where))
            self.ui(self._render_clients, rows)
        threading.Thread(target=probe, daemon=True).start()

    def _render_clients(self, rows) -> None:
        tv = self.clients_tv
        tv.delete(*tv.get_children())
        self._client_rows = {}
        for c, found, reg, where in rows:
            tag = "ok" if reg else ("missing" if found else "manual")
            iid = tv.insert("", "end", values=(c.label, "yes" if found else "no",
                                               "✔ connected" if reg else ("○ not connected" if found else "—"),
                                               where), tags=(tag,))
            self._client_rows[iid] = c

    def clients_action(self, connect: bool, chosen) -> None:
        if chosen is not None and not chosen:
            messagebox.showinfo("Kraken AI", "Select one or more AI tools in the list first.")
            return
        only = ",".join(c.key for c in chosen) if chosen else None

        def job():
            import cli
            if connect:
                cli.register_clients(only, log=self.log)
            else:
                cli.unregister_clients(only, log=self.log)

        self.work("Updating AI clients", job, done=lambda _e: self.refresh_clients())

    def _page_prompt(self, p: tk.Frame) -> None:
        self.header(p, "Prompt",
                    "Send a task to your AI agent. It picks it up through the kraken-ai MCP server "
                    "(tool: terminal_wait_for_prompt) and answers in your AI tool.")
        c = self.card(p, fill="x")
        self.prompt_txt = tk.Text(c, height=6, bg="#071012", fg=TEXT, insertbackground=ACCENT,
                                  font=(self.F, 11), relief="flat", padx=10, pady=8, wrap="word",
                                  highlightthickness=1, highlightbackground=BORDER,
                                  highlightcolor=ACCENT)
        self.prompt_txt.pack(fill="x")
        self.prompt_txt.bind("<Control-Return>", lambda _e: (self.send_prompt(), "break")[1])
        row = tk.Frame(c, bg=CARD)
        row.pack(fill="x", pady=(10, 0))
        ttk.Button(row, text="Send  (Ctrl+Enter)", style="Accent.TButton",
                   command=self.send_prompt).pack(side="left")
        self.queue_lbl = self.L(row, "", 9, color=MUTED)
        self.queue_lbl.pack(side="left", padx=12)
        h = self.card(p, fill="both", expand=True, pady=(14, 0))
        self.L(h, "Sent", 9, "bold", color=MUTED).pack(anchor="w", pady=(0, 6))
        self.sent_tv = self._tree(h, [("id", "ID", 130), ("text", "Prompt", 600)])

    def send_prompt(self) -> None:
        text = self.prompt_txt.get("1.0", "end").strip()
        if not text:
            return
        if not self.health:
            messagebox.showwarning("Kraken AI", "The server is offline — start it on the Dashboard.")
            return

        def job():
            r = core.submit_prompt(text)
            pid = str(r.get("prompt_id", "?"))[:12]
            self.ui(self._after_send, pid, text)

        self.work("Sending prompt", job)

    def _after_send(self, pid: str, text: str) -> None:
        self.sent_tv.insert("", 0, values=(pid, text.replace("\n", " ")[:200]), tags=("ok",))
        self.prompt_txt.delete("1.0", "end")
        try:
            s = core.queue_status()
            self.queue_lbl.configure(text=f"pending: {s.get('prompts_pending', 0)}   ·   "
                                          f"agent listening: {'yes' if s.get('session_active') else 'no'}")
        except OSError:
            pass

    def _page_logs(self, p: tk.Frame) -> None:
        self.header(p, "Logs", str(core.LOG_FILE))
        bar = tk.Frame(p, bg=BG)
        bar.pack(fill="x", pady=(0, 10))
        ttk.Button(bar, text="Refresh", style="Ghost.TButton", command=self.refresh_logs).pack(side="left")
        ttk.Button(bar, text="Open folder", style="Ghost.TButton",
                   command=lambda: open_path(core.LOG_DIR)).pack(side="left", padx=8)
        self.auto_logs = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text="Auto-refresh", variable=self.auto_logs,
                        style="TCheckbutton").pack(side="left", padx=8)
        c = self.card(p, fill="both", expand=True)
        self.logs_box = self._textbox(c, height=20)

    def refresh_logs(self) -> None:
        text = core.tail_log(400) or "(no log yet)"
        b = self.logs_box
        at_end = b.yview()[1] > 0.98
        b.configure(state="normal")
        b.delete("1.0", "end")
        b.insert("end", text)
        b.configure(state="disabled")
        if at_end:
            b.see("end")

    def _page_settings(self, p: tk.Frame) -> None:
        self.header(p, "Settings", "Startup, maintenance and locations.")
        c = self.card(p, fill="x", pady=(0, 14))
        self.auto_var = tk.BooleanVar()
        ttk.Checkbutton(c, text="Start the Kraken server automatically when I log in",
                        variable=self.auto_var, command=self.toggle_autostart).pack(anchor="w")
        self.L(c, "Linux: systemd user service (restarts on crash).   Windows: sign-in startup entry.",
               9, color=MUTED).pack(anchor="w", pady=(4, 0))

        m = self.card(p, fill="x", pady=(0, 14))
        self.L(m, "Maintenance", 11, "bold").pack(anchor="w", pady=(0, 8))
        row = tk.Frame(m, bg=CARD)
        row.pack(anchor="w")
        ttk.Button(row, text="Run full setup again", style="Ghost.TButton",
                   command=self.full_setup).pack(side="left")
        ttk.Button(row, text="Reinstall Python packages", style="Ghost.TButton",
                   command=lambda: self.work("Reinstalling packages",
                                             lambda: core.setup(self.log, force=True))).pack(side="left", padx=8)
        ttk.Button(row, text="Uninstall Kraken…", style="Danger.TButton",
                   command=self.uninstall).pack(side="left")

        info = self.card(p, fill="x")
        self.L(info, "Locations", 11, "bold").pack(anchor="w", pady=(0, 8))
        for label, path in (("Program", core.REPO), ("Data", core.DATA), ("Downloaded tools", core.TOOLS_BIN),
                            ("Python", core.VENV_PY)):
            r = tk.Frame(info, bg=CARD)
            r.pack(fill="x", pady=2)
            self.L(r, label, 10, color=MUTED, width=16).pack(side="left")
            lnk = self.L(r, str(path), 10, color=ACCENT, cursor="hand2")
            lnk.pack(side="left")
            lnk.bind("<Button-1>", lambda _e, pp=path: open_path(pp if pp.is_dir() else pp.parent))
        r = tk.Frame(info, bg=CARD)
        r.pack(fill="x", pady=(8, 0))
        lnk = self.L(r, f"Project page: {REPO_URL}", 10, color=ACCENT, cursor="hand2")
        lnk.pack(side="left")
        lnk.bind("<Button-1>", lambda _e: webbrowser.open(REPO_URL))

    # ── actions ─────────────────────────────────────────────────────────────
    def toggle_autostart(self) -> None:
        on = self.auto_var.get()
        self.work("Updating autostart", lambda: core.set_autostart(on, self.log))

    def mcp_test(self) -> None:
        self.mcp_lbl.configure(text="testing…", fg=MUTED)

        def job():
            r = core.mcp_check()
            if r.ok:
                self.log(f"✔ MCP OK — {r.server}, {r.tools} tools ({', '.join(r.sample or [])})")
                self.ui(self.mcp_lbl.configure, text=f"✔ {r.tools} tools", fg=GREEN)
            else:
                self.log(f"✘ MCP test failed: {r.error}")
                self.ui(self.mcp_lbl.configure, text="✘ failed", fg=RED)

        self.work("Testing MCP", job)

    def full_setup(self) -> None:
        def job():
            import cli
            self.log("→ [1/4] Python environment")
            core.setup(self.log)
            self.log("→ [2/4] Connecting AI tools")
            cli.register_clients(None, log=self.log)
            self.log("→ [3/4] Start at login")
            core.set_autostart(True, self.log)
            self.log("→ [4/4] Starting server")
            core.start(self.log)
            self.log("✔ Kraken is ready. Restart your AI tools once to load it.")

        self.show("dashboard")
        self.work("Setting up Kraken", job)

    def uninstall(self) -> None:
        if not messagebox.askyesno("Uninstall Kraken AI",
                                   "Remove autostart, AI-client registrations and shortcuts?\n\n"
                                   "Your files stay where they are."):
            return

        def job():
            import cli
            core.set_autostart(False, self.log)
            core.stop(self.log)
            cli.unregister_clients(None, log=self.log)
            core.remove_launchers(self.log)
            self.log("✔ uninstalled")

        self.work("Uninstalling", job)


def open_path(path) -> None:
    path = str(path)
    try:
        if core.IS_WIN:
            os.startfile(path)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        messagebox.showerror("Kraken AI", str(e))


def main() -> int:
    page = sys.argv[sys.argv.index("--page") + 1] if "--page" in sys.argv else "dashboard"
    try:
        root = tk.Tk(className="Kraken AI")
    except tk.TclError as e:
        print(f"Cannot open a window ({e}). Use the command line: kraken help", file=sys.stderr)
        return 1
    app = App(root)
    if page in app.pages:
        app.show(page)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
