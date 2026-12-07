#!/usr/bin/env python3
"""
Kraken AI — Visual Formatting Engine v4.6.1 "VoidSpectre"

Theme: Amethyst / Obsidian / Phantom
Primary: Deep violet → electric purple gradient
Secondary: Obsidian blacks and gunmetal grays  
Accent: Phantom silver and spectral cyan

Author: Kraken AI Team
Version: 4.6.1
"""

import logging
import re
from typing import Dict, Any, List, Optional
from enum import Enum

logger = logging.getLogger(__name__)

VERSION = "4.6.1"
CODENAME = "VoidSpectre"
BUILD_DATE = "2026-02-09"

# ============================================================================
# COLORS — Amethyst / Obsidian / Phantom
# ============================================================================

COLORS = {
    # Reset & Styles
    'RESET': '\033[0m',
    'BOLD': '\033[1m', 'DIM': '\033[2m', 'ITALIC': '\033[3m',
    'UNDERLINE': '\033[4m',
    # Standard
    'BLACK': '\033[30m', 'RED': '\033[31m', 'GREEN': '\033[32m',
    'YELLOW': '\033[33m', 'BLUE': '\033[34m', 'MAGENTA': '\033[35m',
    'CYAN': '\033[36m', 'WHITE': '\033[37m',
    # Bright
    'BRIGHT_BLACK': '\033[90m', 'BRIGHT_RED': '\033[91m',
    'BRIGHT_GREEN': '\033[92m', 'BRIGHT_YELLOW': '\033[93m',
    'BRIGHT_BLUE': '\033[94m', 'BRIGHT_MAGENTA': '\033[95m',
    'BRIGHT_CYAN': '\033[96m', 'BRIGHT_WHITE': '\033[97m',
    # Backgrounds
    'BG_RED': '\033[41m', 'BG_GREEN': '\033[42m',
    'BG_YELLOW': '\033[43m', 'BG_BLUE': '\033[44m',
    'BG_MAGENTA': '\033[45m', 'BG_CYAN': '\033[46m',

    # ── PRIMARY: AMETHYST GRADIENT ──
    'AMBER_DARK': '\033[38;5;54m',        # Deep violet
    'AMBER': '\033[38;5;135m',            # Core amethyst purple
    'AMBER_BRIGHT': '\033[38;5;177m',     # Bright lavender
    'AMBER_GLOW': '\033[38;5;183m',       # Glowing orchid
    'ORANGE_BURNT': '\033[38;5;93m',      # Dark magenta
    'ORANGE_WARM': '\033[38;5;141m',      # Soft violet
    'HONEY': '\033[38;5;219m',            # Rose-pink

    # ── SECONDARY: OBSIDIAN ──
    'OBSIDIAN': '\033[38;5;233m',         # Near-black
    'STEEL': '\033[38;5;240m',            # Steel gray
    'STEEL_LIGHT': '\033[38;5;245m',      # Light steel
    'SILVER': '\033[38;5;250m',           # Silver
    'CHALK': '\033[38;5;255m',            # Near-white chalk

    # ── ACCENT: PHANTOM ──
    'ARCTIC': '\033[38;5;147m',           # Phantom lilac
    'ARCTIC_PALE': '\033[38;5;189m',      # Spectral lavender
    'ARCTIC_DEEP': '\033[38;5;99m',       # Deep phantom violet
    'FROST': '\033[38;5;225m',            # Ghostly pink-white

    # ── GRADIENT STEPS (for banners) ──
    'GRAD_1': '\033[38;5;53m',   # deepest void purple
    'GRAD_2': '\033[38;5;54m',   # dark violet
    'GRAD_3': '\033[38;5;91m',   # royal purple
    'GRAD_4': '\033[38;5;129m',  # vivid purple
    'GRAD_5': '\033[38;5;135m',  # amethyst
    'GRAD_6': '\033[38;5;171m',  # bright orchid
    'GRAD_7': '\033[38;5;177m',  # luminous lavender

    # ── SEMANTIC ──
    'SUCCESS': '\033[38;5;76m',           # Fresh green
    'WARNING': '\033[38;5;208m',          # Orange warning
    'ERROR': '\033[38;5;196m',            # Red error
    'CRITICAL': '\033[1;38;5;196m',       # Bold red
    'INFO': '\033[38;5;39m',              # Arctic blue info
    'DEBUG': '\033[38;5;240m',            # Steel debug

    # ── SEVERITY BADGES ──
    'VULN_CRITICAL': '\033[48;5;196m\033[38;5;15m\033[1m',
    'VULN_HIGH': '\033[38;5;196m\033[1m',
    'VULN_MEDIUM': '\033[38;5;208m\033[1m',
    'VULN_LOW': '\033[38;5;220m',
    'VULN_INFO': '\033[38;5;39m',

    # ── TOOL STATUS ──
    'TOOL_RUNNING': '\033[38;5;39m',
    'TOOL_SUCCESS': '\033[38;5;76m\033[1m',
    'TOOL_FAILED': '\033[38;5;196m\033[1m',
    'TOOL_TIMEOUT': '\033[38;5;208m\033[1m',

    # ── LEGACY COMPAT ALIASES ──
    'MATRIX_GREEN': '\033[38;5;76m',
    'HACKER_RED': '\033[38;5;196m',
    'NEON_BLUE': '\033[38;5;39m',
    'CYBER_ORANGE': '\033[38;5;208m',
    'ELECTRIC_PURPLE': '\033[38;5;171m',
    'TERMINAL_GREEN': '\033[38;5;76m',
    'GHOST_WHITE': '\033[38;5;255m',
    'TERMINAL_GRAY': '\033[38;5;240m',
}

PROGRESS_STYLES = {
    'dots': ['⠋', '⠙', '⠹', '⠸', '⠼', '⠴', '⠦', '⠧', '⠇', '⠏'],
    'bars': ['▏', '▎', '▍', '▌', '▋', '▊', '▉', '█'],
    'blocks': ['░', '▒', '▓', '█'],
    'ember': ['◇', '◆', '◈', '◆'],
}



# ── BOX DRAWING STYLES ──
BOX_STYLES = {
    'rounded': {
        'tl': '╭', 'tr': '╮', 'bl': '╰', 'br': '╯',
        'h': '─', 'v': '│', 'lj': '├', 'rj': '┤',
        'tj': '┬', 'bj': '┴', 'x': '┼',
    },
    'heavy': {
        'tl': '┏', 'tr': '┓', 'bl': '┗', 'br': '┛',
        'h': '━', 'v': '┃', 'lj': '┣', 'rj': '┫',
        'tj': '┳', 'bj': '┻', 'x': '╋',
    },
    'double': {
        'tl': '╔', 'tr': '╗', 'bl': '╚', 'br': '╝',
        'h': '═', 'v': '║', 'lj': '╠', 'rj': '╣',
        'tj': '╦', 'bj': '╩', 'x': '╬',
    },
    'ascii': {
        'tl': '+', 'tr': '+', 'bl': '+', 'br': '+',
        'h': '-', 'v': '|', 'lj': '+', 'rj': '+',
        'tj': '+', 'bj': '+', 'x': '+',
    },
}

# Default box style
DEFAULT_BOX_STYLE = 'rounded'


class Colors:
    """ANSI color codes as class attributes — backward compatible"""
    RESET = '\033[0m'
    BLACK = '\033[30m'; RED = '\033[31m'; GREEN = '\033[32m'
    YELLOW = '\033[33m'; BLUE = '\033[34m'; MAGENTA = '\033[35m'
    CYAN = '\033[36m'; WHITE = '\033[37m'
    BRIGHT_BLACK = '\033[90m'; BRIGHT_RED = '\033[91m'
    BRIGHT_GREEN = '\033[92m'; BRIGHT_YELLOW = '\033[93m'
    BRIGHT_BLUE = '\033[94m'; BRIGHT_MAGENTA = '\033[95m'
    BRIGHT_CYAN = '\033[96m'; BRIGHT_WHITE = '\033[97m'
    BOLD_BLACK = '\033[1;30m'; BOLD_RED = '\033[1;31m'
    BOLD_GREEN = '\033[1;32m'; BOLD_YELLOW = '\033[1;33m'
    BOLD_BLUE = '\033[1;34m'; BOLD_MAGENTA = '\033[1;35m'
    BOLD_CYAN = '\033[1;36m'; BOLD_WHITE = '\033[1;37m'
    BG_RED = '\033[41m'; BG_GREEN = '\033[42m'
    BG_YELLOW = '\033[43m'; BG_BLUE = '\033[44m'
    BOLD = '\033[1m'; DIM = '\033[2m'; UNDERLINE = '\033[4m'
    MATRIX_GREEN = '\033[38;5;76m'; HACKER_RED = '\033[38;5;196m'
    NEON_BLUE = '\033[38;5;39m'; CYBER_ORANGE = '\033[38;5;208m'
    ELECTRIC_PURPLE = '\033[38;5;171m'


class Severity(Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


SEVERITY_COLORS = {
    Severity.CRITICAL: Colors.BOLD_RED,
    Severity.HIGH: Colors.RED,
    Severity.MEDIUM: Colors.YELLOW,
    Severity.LOW: Colors.CYAN,
    Severity.INFO: Colors.WHITE,
}


class ModernVisualEngine:
    """
    Kraken AI v4.6.1 "VoidSpectre" Visual Engine
    Theme: Amethyst / Obsidian / Phantom
    """

    VERSION = VERSION
    CODENAME = CODENAME
    COLORS = COLORS
    PROGRESS_STYLES = PROGRESS_STYLES

    def __init__(self):
        self.colors = Colors

    # ── BANNER ──────────────────────────────────────────────────────

    def banner(self) -> str:
        C = COLORS
        R = C['RESET']; B = C['BOLD']; D = C['DIM']
        G1 = C['GRAD_1']; G2 = C['GRAD_2']; G3 = C['GRAD_3']
        G4 = C['GRAD_4']; G5 = C['GRAD_5']; G6 = C['GRAD_6']; G7 = C['GRAD_7']
        AB = C['AMBER_BRIGHT']; AR = C['ARCTIC']; AD = C['ARCTIC_DEEP']
        S = C['STEEL_LIGHT']; CH = C['CHALK']; FR = C['FROST']
        SU = C['SUCCESS']; HN = C['HONEY']; ST = C['STEEL']
        OW = C['ORANGE_WARM']; AM = C['AMBER']
        WR = C['WARNING']; ER = C['ERROR']; NB = C['NEON_BLUE']

        # Inner display width of box (between border chars)
        W = 99
        E = "\u2550" * W  # ═ repeated
        S_ = " " * W      # space fill

        # Padding helper: vis = visible DISPLAY columns used (accounting for emoji widths)
        def _p(vis):
            return " " * max(0, W - vis)

        return f"""
{G1}{B}\u2554{E}\u2557{R}
{G2}{B}\u2551{R}{S_}{G2}{B}\u2551{R}
{G2}{B}\u2551{R}     {G3}{B}\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2557 \u2588\u2588\u2588\u2588\u2588\u2588\u2557  \u2588\u2588\u2588\u2588\u2588\u2588\u2557       \u2588\u2588\u2588\u2557   \u2588\u2588\u2588\u2551\u2588\u2588\u2588\u2588\u2588\u2588\u2557          \u2588\u2588\u2588\u2588\u2588\u2557 \u2588\u2588\u2551{R}{_p(75)}{G2}{B}\u2551{R}
{G2}{B}\u2551{R}     {G4}{B}\u2588\u2588\u2554\u2550\u2550\u2550\u2550\u255d\u2588\u2588\u2554\u2550\u2550\u2550\u2588\u2588\u2557\u2588\u2588\u2554\u2550\u2550\u2550\u2550\u255d       \u2588\u2588\u2588\u2588\u2557 \u2588\u2588\u2588\u2588\u2551\u2588\u2588\u2554\u2550\u2550\u2588\u2588\u2557        \u2588\u2588\u2554\u2550\u2550\u2588\u2588\u2557\u2588\u2588\u2551{R}{_p(75)}{G2}{B}\u2551{R}
{G3}{B}\u2551{R}     {G5}{B}\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2557\u2588\u2588\u2551   \u2588\u2588\u2551\u2588\u2588\u2551            \u2588\u2588\u2554\u2588\u2588\u2588\u2588\u2554\u2588\u2588\u2551\u2588\u2588\u2551  \u2588\u2588\u2551        \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2551\u2588\u2588\u2551{R}{_p(75)}{G3}{B}\u2551{R}
{G4}{B}\u2551{R}     {G5}{B}\u255a\u2550\u2550\u2550\u2550\u2588\u2588\u2551\u2588\u2588\u2551   \u2588\u2588\u2551\u2588\u2588\u2551            \u2588\u2588\u2551\u255a\u2588\u2588\u2554\u255d\u2588\u2588\u2551\u2588\u2588\u2551  \u2588\u2588\u2551        \u2588\u2588\u2554\u2550\u2550\u2588\u2588\u2551\u2588\u2588\u2551{R}{_p(75)}{G4}{B}\u2551{R}
{G5}{B}\u2551{R}     {G6}{B}\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2551\u255a\u2588\u2588\u2588\u2588\u2588\u2588\u2554\u255d\u255a\u2588\u2588\u2588\u2588\u2588\u2588\u2557\u2588\u2588\u2557    \u2588\u2588\u2551 \u255a\u2550\u255d \u2588\u2588\u2551\u2588\u2588\u2588\u2588\u2588\u2588\u2554\u255d\u2588\u2588\u2557    \u2588\u2588\u2551  \u2588\u2588\u2551\u2588\u2588\u2551{R}{_p(74)}{G5}{B}\u2551{R}
{G5}{B}\u2551{R}     {G7}{B}\u255a\u2550\u2550\u2550\u2550\u2550\u2550\u255d \u255a\u2550\u2550\u2550\u2550\u2550\u255d  \u255a\u2550\u2550\u2550\u2550\u2550\u255d\u255a\u2550\u255d    \u255a\u2550\u255d     \u255a\u2550\u255d\u255a\u2550\u2550\u2550\u2550\u2550\u255d \u255a\u2550\u255d    \u255a\u2550\u255d  \u255a\u2550\u255d\u255a\u2550\u255d{R}{_p(74)}{G5}{B}\u2551{R}
{G5}{B}\u2551{R}{S_}{G5}{B}\u2551{R}
{G6}{B}\u2560{E}\u2563{R}
{G6}{B}\u2551{R}  {FR}\U0001f47b VoidSpectre{R}  {ST}\u2500\u2500{R}  {AB}v{VERSION}{R}  {S}({BUILD_DATE}){R}{_p(42)}{G6}{B}\u2551{R}
{G6}{B}\u2551{R}  {AR}\U0001f5e1\ufe0f  From the void we observe. Through the spectre, we strike.{R}{_p(63)}{G6}{B}\u2551{R}
{G6}{B}\u2560{E}\u2563{R}
{G7}{B}\u2551{R}  {OW}\U0001f989 NightOwl{R}  {D}\u2500 "Sees what others can\'t in the dark of the binary"{R}{_p(67)}{G7}{B}\u2551{R}
{G7}{B}\u2560{E}\u2563{R}
{G7}{B}\u2551{R}  {NB}\u26a1 74 MCP Tools{R}  {ST}\u2502{R}  {NB}233 API Routes{R}  {ST}\u2502{R}  {NB}30 Modules{R}  {ST}\u2502{R}  {NB}\U0001f989 12 RE Tools{R}{_p(70)}{G7}{B}\u2551{R}
{G7}{B}\u2551{R}  {AM}\U0001f512 AES Encrypted Credentials{R}  {ST}\u2502{R}  {AM}\U0001f4e1 Real-time Awareness{R}  {ST}\u2502{R}  {AM}\U0001f9e0 Persistent Memory{R}{_p(82)}{G7}{B}\u2551{R}
{G7}{B}\u2560{E}\u2563{R}
{G7}{B}\u2551{R}  {HN}\U0001f480 Bug Bounty{R}  {ST}\u2022{R}  {HN}\U0001f3c1 CTF{R}  {ST}\u2022{R}  {HN}\U0001f3af Red Team{R}  {ST}\u2022{R}  {HN}\U0001f52c RE{R}  {ST}\u2022{R}  {HN}\u2601\ufe0f  Cloud Security{R}{_p(75)}{G7}{B}\u2551{R}
{G7}{B}\u2551{R}{S_}{G7}{B}\u2551{R}
{G7}{B}\u255a{E}\u255d{R}
"""

    def short_banner(self) -> str:
        C = COLORS
        return (f"{C['AMBER']}{C['BOLD']}"
                f"[Kraken AI v{VERSION} \"{CODENAME}\"]"
                f"{C['RESET']}")

    # ── STATUS ─────────────────────────────────────────────────────

    def format_status(self, message: str, status: str = "info") -> str:
        status_map = {
            "info": (COLORS['ARCTIC'], "ℹ️"),
            "success": (COLORS['SUCCESS'], "✅"),
            "warning": (COLORS['WARNING'], "⚠️"),
            "error": (COLORS['ERROR'], "❌"),
            "critical": (COLORS['CRITICAL'], "🚨"),
        }
        color, icon = status_map.get(status.lower(), (COLORS['CHALK'], "•"))
        return f"{color}{icon} {message}{COLORS['RESET']}"

    def format_progress(self, task: str, current: int, total: int,
                        width: int = 30) -> str:
        if total <= 0:
            pct = 0; filled = 0
        else:
            pct = int((current / total) * 100)
            filled = int(width * current / total)
        bar = '█' * filled + '░' * (width - filled)
        C = COLORS
        if pct < 33:
            color = C['ORANGE_WARM']
        elif pct < 66:
            color = C['AMBER']
        else:
            color = C['SUCCESS']
        return (f"{C['AMBER_DARK']}{task}:{C['RESET']} "
                f"{color}[{bar}]{C['RESET']} {pct}% ({current}/{total})")

    @staticmethod
    def render_progress_bar(progress: float, width: int = 30,
                            style: str = 'blocks', label: str = "",
                            eta: str = "", speed: str = None) -> str:
        C = COLORS
        progress = max(0.0, min(1.0, progress))
        pct = int(progress * 100)
        filled = int(width * progress)
        bar = '█' * filled + '░' * (width - filled)
        if pct < 33:
            color = C['ORANGE_WARM']
        elif pct < 66:
            color = C['AMBER']
        else:
            color = C['SUCCESS']
        parts = []
        if label:
            parts.append(f"{C['AMBER_DARK']}{label}{C['RESET']}")
        parts.append(f"{color}[{bar}]{C['RESET']} {pct}%")
        if eta:
            parts.append(f"ETA: {eta}")
        if speed:
            parts.append(f"@ {speed}")
        return " ".join(parts)

    @staticmethod
    def create_progress_bar(current: int, total: int, width: int = 50,
                            tool: str = "") -> str:
        if total <= 0:
            pct = 0.0
        else:
            pct = min(100.0, (current / total) * 100)
        filled = int(width * pct / 100)
        bar = "█" * filled + "░" * (width - filled)
        C = COLORS
        return f"""
{C['AMBER_DARK']}┌─ {tool} ─{'─' * max(0, width - len(tool) - 4)}┐
│ {C['AMBER']}{bar}{C['AMBER_DARK']} │ {pct:6.1f}%
└─{'─' * (width + 10)}┘{C['RESET']}"""

    # ── DASHBOARD ──────────────────────────────────────────────────

    @staticmethod
    def create_live_dashboard(processes: Dict[int, Dict[str, Any]]) -> str:
        C = COLORS
        AD = C['AMBER_DARK']; AM = C['AMBER']; ST = C['STEEL_LIGHT']
        if not processes:
            return f"""
{AD}╭──────────────────────────────────────────────────────────────────────────────────────────╮
│ {C['ARCTIC']}📊 KRAKEN AI LIVE DASHBOARD{AD}  {C['STEEL']}🦉 NightOwl{AD}                                              │
├──────────────────────────────────────────────────────────────────────────────────────────┤
│ {C['STEEL']}No active processes{AD}                                                                   │
╰──────────────────────────────────────────────────────────────────────────────────────────╯{C['RESET']}
"""
        lines = [
            f"{AD}╭──────────────────────────────────────────────────────────────────────────────────────────╮",
            f"│ {C['ARCTIC']}📊 KRAKEN AI LIVE DASHBOARD{AD}  {C['STEEL']}🦉 NightOwl{AD}                                              │",
            f"├──────────────────────────────────────────────────────────────────────────────────────────┤",
        ]
        for pid, info in processes.items():
            status = info.get("status", "unknown")
            command = info.get("command", "unknown")
            dur = info.get("duration", 0)
            sc = C["SUCCESS"] if status == "running" else C["ERROR"]
            d = f" | {dur:.1f}s" if dur > 0 else ""
            lines.append(
                f"│ {C['ORANGE_WARM']}PID {pid}{AD} | "
                f"{sc}{status}{AD} | "
                f"{C['CHALK']}{command}{d}{AD} │"
            )
        lines.append(f"╰──────────────────────────────────────────────────────────────────────────────────────────╯{C['RESET']}")
        return "\n".join(lines)

    # ── CARDS ──────────────────────────────────────────────────────

    @staticmethod
    def format_vulnerability_card(vuln_data: Dict[str, Any]) -> str:
        severity = vuln_data.get("severity", "unknown").upper()
        name = vuln_data.get("name", "Unknown Vulnerability")
        description = vuln_data.get("description", "No description")
        sev_colors = {
            "CRITICAL": COLORS["VULN_CRITICAL"], "HIGH": COLORS["VULN_HIGH"],
            "MEDIUM": COLORS["VULN_MEDIUM"], "LOW": COLORS["VULN_LOW"],
            "INFO": COLORS["VULN_INFO"],
        }
        color = sev_colors.get(severity, COLORS["STEEL"])
        C = COLORS
        return f"""
{color}┌─ 🚨 VULNERABILITY ───────────────────────────────────────────────┐
│ {C['CHALK']}{name}{color}
│ {C['STEEL_LIGHT']}Severity: {color}{severity}{color}
│ {C['STEEL_LIGHT']}{description}{color}
└─────────────────────────────────────────────────────────────────┘{C['RESET']}"""

    @staticmethod
    def format_error_card(error_type: str, tool_name: str,
                          error_message: str, recovery_action: str = "") -> str:
        C = COLORS
        card = f"""
{C['ERROR']}┌─ 🔥 ERROR ───────────────────────────────────────────────────────┐{C['RESET']}
{C['ERROR']}│ {C['CHALK']}Tool: {tool_name}{C['ERROR']} │{C['RESET']}
{C['ERROR']}│ {C['CHALK']}Type: {error_type}{C['ERROR']} │{C['RESET']}
{C['ERROR']}│ {C['CHALK']}Error: {error_message}{C['ERROR']} │{C['RESET']}"""
        if recovery_action:
            card += f"""
{C['ERROR']}│ {C['SUCCESS']}Recovery: {recovery_action}{C['ERROR']} │{C['RESET']}"""
        card += f"""
{C['ERROR']}└─────────────────────────────────────────────────────────────────┘{C['RESET']}"""
        return card

    @staticmethod
    def format_tool_status(tool_name: str, status: str, target: str = "",
                           progress: float = 0.0) -> str:
        C = COLORS
        sc_map = {
            "RUNNING": C["TOOL_RUNNING"], "SUCCESS": C["TOOL_SUCCESS"],
            "FAILED": C["TOOL_FAILED"], "TIMEOUT": C["TOOL_TIMEOUT"],
        }
        color = sc_map.get(status.upper(), C["AMBER"])
        pbar = ""
        if progress > 0:
            f_ = int(20 * progress); e_ = 20 - f_
            pbar = (f" [{C['SUCCESS']}{'█'*f_}"
                    f"{C['STEEL']}{'░'*e_}{C['RESET']}] "
                    f"{progress*100:.1f}%")
        return (f"{color}🔧 {tool_name.upper()}{C['RESET']} | "
                f"{color}{status}{C['RESET']} | "
                f"{C['CHALK']}{target}{C['RESET']}{pbar}")

    @staticmethod
    def create_section_header(title: str, icon: str = "🧠",
                              color: str = "AMBER") -> str:
        hc = COLORS.get(color, COLORS["AMBER"])
        return f"""
{hc}{'═' * 70}{COLORS['RESET']}
{hc}{icon} {title.upper()}{COLORS['RESET']}
{hc}{'═' * 70}{COLORS['RESET']}"""

    # ── TABLE ──────────────────────────────────────────────────────

    def format_table(self, headers: List[str], rows: List[List[str]],
                     title: str = "") -> str:
        if not headers or not rows:
            return ""
        widths = [len(h) for h in headers]
        for row in rows:
            for i, cell in enumerate(row):
                if i < len(widths):
                    widths[i] = max(widths[i], len(str(cell)))
        C = COLORS
        lines = []
        if title:
            lines.append(f"\n{C['BOLD']}{C['AMBER']}{title}{C['RESET']}")
        sep = "─" * (sum(widths) + len(widths) * 3 + 1)
        lines.append(f"{C['AMBER_DARK']}┌{sep}┐{C['RESET']}")
        hl = f"{C['AMBER_DARK']}│{C['RESET']} "
        for i, h in enumerate(headers):
            hl += (f"{C['BOLD']}{h:<{widths[i]}}{C['RESET']} "
                   f"{C['AMBER_DARK']}│{C['RESET']} ")
        lines.append(hl)
        lines.append(f"{C['AMBER_DARK']}├{sep}┤{C['RESET']}")
        for row in rows:
            rl = f"{C['AMBER_DARK']}│{C['RESET']} "
            for i, cell in enumerate(row):
                if i < len(widths):
                    rl += (f"{str(cell):<{widths[i]}} "
                           f"{C['AMBER_DARK']}│{C['RESET']} ")
            lines.append(rl)
        lines.append(f"{C['AMBER_DARK']}└{sep}┘{C['RESET']}")
        return "\n".join(lines)


    # ── BOX BUILDER ────────────────────────────────────────────────

    @staticmethod
    def box(content: str, title: str = "", width: int = 70,
            style: str = "rounded", color: str = "AMBER_DARK",
            title_color: str = "AMBER_BRIGHT") -> str:
        """
        Draw a box around content using the specified box style.
        
        Args:
            content: Text content (can be multi-line)
            title: Optional title for the box
            width: Box width
            style: Box style (rounded, heavy, double, ascii)
            color: Border color key
            title_color: Title color key
        """
        bs = BOX_STYLES.get(style, BOX_STYLES['rounded'])
        C = COLORS
        bc = C.get(color, C['AMBER_DARK'])
        tc = C.get(title_color, C['AMBER_BRIGHT'])
        R = C['RESET']
        
        inner_w = width - 2  # account for side borders
        lines = []
        
        # Top border
        if title:
            title_str = f" {title} "
            pad = inner_w - len(title_str)
            top = f"{bc}{bs['tl']}{bs['h']}{tc}{title_str}{bc}{bs['h'] * pad}{bs['tr']}{R}"
        else:
            top = f"{bc}{bs['tl']}{bs['h'] * inner_w}{bs['tr']}{R}"
        lines.append(top)
        
        # Content lines
        for line in content.split('\n'):
            # Strip ANSI for padding calculation
            clean = re.sub(r'\033\[[0-9;]*m', '', line)
            pad = max(0, inner_w - len(clean) - 1)
            lines.append(f"{bc}{bs['v']}{R} {line}{' ' * pad}{bc}{bs['v']}{R}")
        
        # Bottom border
        lines.append(f"{bc}{bs['bl']}{bs['h'] * inner_w}{bs['br']}{R}")
        
        return '\n'.join(lines)

    @staticmethod
    def divider(width: int = 70, style: str = "rounded",
                color: str = "AMBER_DARK", label: str = "") -> str:
        """Draw a horizontal divider with optional label."""
        bs = BOX_STYLES.get(style, BOX_STYLES['rounded'])
        C = COLORS
        bc = C.get(color, C['AMBER_DARK'])
        R = C['RESET']
        if label:
            pad = (width - len(label) - 4) // 2
            return f"{bc}{bs['lj']}{bs['h'] * pad} {label} {bs['h'] * (width - pad - len(label) - 4)}{bs['rj']}{R}"
        return f"{bc}{bs['lj']}{bs['h'] * (width - 2)}{bs['rj']}{R}"

    @staticmethod  
    def key_value_box(data: dict, title: str = "", width: int = 70,
                      style: str = "rounded") -> str:
        """
        Format a dict as a pretty key-value box.
        
        Args:
            data: Dictionary of key-value pairs
            title: Box title
            width: Box width
            style: Box style
        """
        C = COLORS
        lines = []
        max_key = max((len(str(k)) for k in data.keys()), default=10)
        for k, v in data.items():
            lines.append(f"{C['AMBER']}{str(k):<{max_key}}{C['RESET']}  {C['CHALK']}{v}{C['RESET']}")
        content = '\n'.join(lines)
        return ModernVisualEngine.box(content, title=title, width=width, style=style)

    @staticmethod
    def scan_result_card(tool: str, target: str, status: str,
                         duration: float = 0, findings: int = 0,
                         details: str = "") -> str:
        """Format a scan result as a styled card."""
        C = COLORS
        sc = C['SUCCESS'] if status.lower() in ('success', 'completed') else C['ERROR']
        icon = '✅' if status.lower() in ('success', 'completed') else '❌'
        
        content = f"{C['ARCTIC']}🔧 {tool.upper()}{C['RESET']}  →  {C['CHALK']}{target}{C['RESET']}\n"
        content += f"{sc}{icon} {status.upper()}{C['RESET']}"
        if duration > 0:
            content += f"  {C['STEEL']}⏱ {duration:.1f}s{C['RESET']}"
        if findings > 0:
            content += f"  {C['WARNING']}🎯 {findings} finding(s){C['RESET']}"
        if details:
            content += f"\n{C['STEEL_LIGHT']}{details}{C['RESET']}"
        
        return ModernVisualEngine.box(content, title="SCAN RESULT", style="heavy",
                                       color="ARCTIC", title_color="FROST")


    # ── CONVENIENCE ────────────────────────────────────────────────

    def success(self, msg: str) -> str:
        return f"{COLORS['SUCCESS']}✅ {msg}{COLORS['RESET']}"

    def error(self, msg: str) -> str:
        return f"{COLORS['ERROR']}❌ {msg}{COLORS['RESET']}"

    def warning(self, msg: str) -> str:
        return f"{COLORS['WARNING']}⚠️ {msg}{COLORS['RESET']}"

    def info(self, msg: str) -> str:
        return f"{COLORS['ARCTIC']}ℹ️ {msg}{COLORS['RESET']}"

    def highlight(self, msg: str) -> str:
        return f"{COLORS['BOLD']}{COLORS['CHALK']}{msg}{COLORS['RESET']}"

    def format_finding(self, title: str, severity: str,
                       description: str, evidence: str = "") -> str:
        su = severity.upper()
        sc = {"CRITICAL": COLORS['BRIGHT_RED'], "HIGH": COLORS['RED'],
              "MEDIUM": COLORS['YELLOW'], "LOW": COLORS['CYAN'],
              "INFO": COLORS['WHITE']}
        color = sc.get(su, COLORS['WHITE'])
        C = COLORS
        lines = [
            f"\n{C['AMBER_DARK']}┌{'─'*60}┐{C['RESET']}",
            f"{C['AMBER_DARK']}│{C['RESET']} {color}[{su}]{C['RESET']} {C['BOLD']}{title}{C['RESET']}",
            f"{C['AMBER_DARK']}├{'─'*60}┤{C['RESET']}",
            f"{C['AMBER_DARK']}│{C['RESET']} {description}",
        ]
        if evidence:
            lines.append(f"{C['AMBER_DARK']}│{C['RESET']} {C['DIM']}Evidence: {evidence}{C['RESET']}")
        lines.append(f"{C['AMBER_DARK']}└{'─'*60}┘{C['RESET']}")
        return "\n".join(lines)

    def format_command_output(self, command: str, output: str,
                              success_flag: bool = True) -> str:
        C = COLORS
        sc = C['SUCCESS'] if success_flag else C['ERROR']
        si = "✓" if success_flag else "✗"
        lines = [
            f"\n{C['AMBER_DARK']}┌{'─'*60}┐{C['RESET']}",
            f"{C['AMBER_DARK']}│{C['RESET']} {C['ARCTIC']}${C['RESET']} {command}",
            f"{C['AMBER_DARK']}├{'─'*60}┤{C['RESET']}",
        ]
        for line in output.split('\n'):
            lines.append(f"{C['AMBER_DARK']}│{C['RESET']} {line}")
        lines.append(f"{C['AMBER_DARK']}├{'─'*60}┤{C['RESET']}")
        lines.append(f"{C['AMBER_DARK']}│{C['RESET']} {sc}{si} Command {'succeeded' if success_flag else 'failed'}{C['RESET']}")
        lines.append(f"{C['AMBER_DARK']}└{'─'*60}┘{C['RESET']}")
        return "\n".join(lines)

    def section_header(self, title: str) -> str:
        C = COLORS
        w = 60
        pad = (w - len(title) - 4) // 2
        return f"\n{C['AMBER']}{'═'*pad} {title} {'═'*pad}{C['RESET']}\n"

    def format_memory_context(self, context: Dict[str, Any]) -> str:
        C = COLORS
        rq = context.get('requirements', [])
        cr = context.get('credentials', [])
        cl = context.get('clarifications', [])
        lines = [
            f"\n{C['AMBER_DARK']}╔{'═'*87}╗{C['RESET']}",
            f"{C['AMBER_DARK']}║{C['RESET']} {C['BOLD']}🧠 VOIDSPECTRE × NIGHTOWL MEMORY{C['RESET']}                                                     {C['AMBER_DARK']}║{C['RESET']}",
            f"{C['AMBER_DARK']}╠{'═'*87}╣{C['RESET']}",
            f"{C['AMBER_DARK']}║{C['RESET']} {C['AMBER']}📋 Requirements:{C['RESET']} {len(rq)} stored                                                     {C['AMBER_DARK']}║{C['RESET']}",
            f"{C['AMBER_DARK']}║{C['RESET']} {C['AMBER']}🔑 Credentials:{C['RESET']} {len(cr)} stored (encrypted)                                           {C['AMBER_DARK']}║{C['RESET']}",
            f"{C['AMBER_DARK']}║{C['RESET']} {C['AMBER']}💬 Clarifications:{C['RESET']} {len(cl)} stored                                                      {C['AMBER_DARK']}║{C['RESET']}",
            f"{C['AMBER_DARK']}║{C['RESET']} {C['AMBER']}🦉 NightOwl RE:{C['RESET']} Ready                                                         {C['AMBER_DARK']}║{C['RESET']}",
            f"{C['AMBER_DARK']}╚{'═'*87}╝{C['RESET']}",
        ]
        return "\n".join(lines)


# ============================================================================
# MODULE-LEVEL CONVENIENCE FUNCTIONS
# ============================================================================

_engine = ModernVisualEngine()

def banner() -> str:
    return _engine.banner()

def short_banner() -> str:
    return _engine.short_banner()

def format_status(message: str, status: str = "info") -> str:
    return _engine.format_status(message, status)

def format_progress(task: str, current: int, total: int) -> str:
    return _engine.format_progress(task, current, total)

def format_table(headers: List[str], rows: List[List[str]], title: str = "") -> str:
    return _engine.format_table(headers, rows, title)

def success(message: str) -> str:
    return _engine.success(message)

def error(message: str) -> str:
    return _engine.error(message)

def warning(message: str) -> str:
    return _engine.warning(message)

def info(message: str) -> str:
    return _engine.info(message)


__all__ = [
    'VERSION', 'CODENAME', 'BUILD_DATE', 'COLORS', 'Colors',
    'Severity', 'SEVERITY_COLORS', 'PROGRESS_STYLES',
    'BOX_STYLES', 'DEFAULT_BOX_STYLE',
    'ModernVisualEngine',
    'banner', 'short_banner', 'format_status', 'format_progress',
    'format_table', 'success', 'error', 'warning', 'info',
]
