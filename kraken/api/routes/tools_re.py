"""
Kraken AI v4.6.1 — NightOwl Reverse Engineering Toolkit
═══════════════════════════════════════════════════════════

Codename: NightOwl 🦉
"Sees what others can't in the dark of the binary"

Provides deep binary analysis, disassembly, symbol extraction,
runtime tracing, pattern recognition, and automated RE workflows.

Supports: ELF, PE/COFF, Mach-O, .NET/CIL binaries.
Auto-detects file format and selects appropriate toolchain.

Tools: nm, readelf, file, strace, ltrace, objdump, hexdump,
       cyclic, pefile, pedump, monodis, rabin2, strings (ASCII+UTF-16LE)

Author: Kraken AI Team
"""

import logging
import os
import shlex
import tempfile
from flask import Blueprint, request, jsonify

logger = logging.getLogger(__name__)

tools_re_bp = Blueprint('tools_re', __name__, url_prefix='/api/tools/re')

# Dependency injection
execute_command = None

def init_app(exec_cmd):
    global execute_command
    execute_command = exec_cmd
    logger.info("🦉 NightOwl RE toolkit routes initialized (ELF + PE/COFF + .NET)")


def _exec(command, timeout=120):
    """Safe execute with fallback"""
    if execute_command:
        return execute_command(command)
    return {"success": False, "error": "execute_command not initialized"}


def _q(path):
    """Quote a file path for shell safety (handles spaces, special chars)"""
    return shlex.quote(path)


def _detect_format(binary_path):
    """Detect binary format using file command output.
    Returns: 'elf', 'pe', 'macho', 'dotnet', or 'unknown'
    """
    import subprocess
    try:
        result = subprocess.run(
            ["file", binary_path],
            capture_output=True, text=True, timeout=10,
            stdin=subprocess.DEVNULL
        )
        output = result.stdout.lower()
        if "elf" in output:
            return "elf"
        elif "pe32" in output or "pe32+" in output or "ms-dos" in output or "coff" in output:
            # Check for .NET inside PE
            if "mono" in output or ".net" in output or "clr" in output:
                return "dotnet"
            return "pe"
        elif "mach-o" in output:
            return "macho"
        elif "mono" in output or ".net" in output:
            return "dotnet"
        else:
            return "unknown"
    except Exception:
        return "unknown"


# ── IDENTIFICATION ────────────────────────────────────────

@tools_re_bp.route("/identify", methods=["POST"])
def identify_binary():
    """Identify binary type, architecture, and protections in one call.
    Auto-detects format (ELF/PE/Mach-O/.NET) and runs appropriate tools."""
    try:
        p = request.json or {}
        binary = p.get("binary", "")
        if not binary:
            return jsonify({"success": False, "error": "binary parameter required"}), 400

        fmt = _detect_format(binary)

        if fmt == "elf":
            cmd = (
                f"echo '=== FILE ===' && file {_q(binary)} && "
                f"echo '\\n=== CHECKSEC ===' && checksec --file={_q(binary)} 2>/dev/null && "
                f"echo '\\n=== ELF HEADER ===' && readelf -h {_q(binary)} 2>/dev/null && "
                f"echo '\\n=== DYNAMIC DEPS ===' && ldd {_q(binary)} 2>/dev/null"
            )
        elif fmt == "pe":
            cmd = (
                f"echo '=== FILE ===' && file {_q(binary)} && "
                f"echo '\\n=== PE HEADERS ===' && objdump -f {_q(binary)} 2>/dev/null && "
                f"echo '\\n=== PE SECTIONS ===' && objdump -h {_q(binary)} 2>/dev/null && "
                f"echo '\\n=== PE IMPORTS ===' && objdump -p {_q(binary)} 2>/dev/null | head -80 && "
                f"echo '\\n=== PE SECURITY (rabin2) ===' && rabin2 -I {_q(binary)} 2>/dev/null"
            )
        elif fmt == "dotnet":
            cmd = (
                f"echo '=== FILE ===' && file {_q(binary)} && "
                f"echo '\\n=== .NET CIL INFO ===' && monodis --assembly {_q(binary)} 2>/dev/null && "
                f"echo '\\n=== .NET TYPES ===' && monodis --typedef {_q(binary)} 2>/dev/null | head -50 && "
                f"echo '\\n=== .NET METHODS ===' && monodis --method {_q(binary)} 2>/dev/null | head -50 && "
                f"echo '\\n=== PE HEADERS ===' && objdump -f {_q(binary)} 2>/dev/null"
            )
        elif fmt == "macho":
            cmd = (
                f"echo '=== FILE ===' && file {_q(binary)} && "
                f"echo '\\n=== MACH-O INFO ===' && rabin2 -I {_q(binary)} 2>/dev/null && "
                f"echo '\\n=== MACH-O SECTIONS ===' && rabin2 -S {_q(binary)} 2>/dev/null && "
                f"echo '\\n=== MACH-O IMPORTS ===' && rabin2 -i {_q(binary)} 2>/dev/null | head -50"
            )
        else:
            cmd = (
                f"echo '=== FILE ===' && file {_q(binary)} && "
                f"echo '\\n=== RABIN2 INFO ===' && rabin2 -I {_q(binary)} 2>/dev/null && "
                f"echo '\\n=== CHECKSEC ===' && checksec --file={_q(binary)} 2>/dev/null && "
                f"echo '\\n=== OBJDUMP HEADERS ===' && objdump -f {_q(binary)} 2>/dev/null"
            )

        logger.info(f"🦉 NightOwl identify [{fmt}]: {binary}")
        result = _exec(cmd)
        if isinstance(result, dict):
            result["detected_format"] = fmt
        return jsonify(result)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@tools_re_bp.route("/file", methods=["POST"])
def file_type():
    """Run file command to identify file type"""
    try:
        p = request.json or {}
        path = p.get("path", "") or p.get("binary", "")
        if not path:
            return jsonify({"success": False, "error": "path parameter required"}), 400
        return jsonify(_exec(f"file {_q(path)}"))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── SYMBOLS & SECTIONS ────────────────────────────────────

@tools_re_bp.route("/nm", methods=["POST"])
def nm_symbols():
    """Extract symbols from binary using nm"""
    try:
        p = request.json or {}
        binary = p.get("binary", "")
        demangle = p.get("demangle", True)
        dynamic = p.get("dynamic", False)
        defined_only = p.get("defined_only", False)
        additional_args = p.get("additional_args", "")

        if not binary:
            return jsonify({"success": False, "error": "binary parameter required"}), 400

        cmd = "nm"
        if demangle:
            cmd += " -C"
        if dynamic:
            cmd += " -D"
        if defined_only:
            cmd += " --defined-only"
        if additional_args:
            cmd += f" {additional_args}"
        cmd += f" {_q(binary)}"

        logger.info(f"🦉 NightOwl nm: {binary}")
        return jsonify(_exec(cmd))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@tools_re_bp.route("/readelf", methods=["POST"])
def readelf_analysis():
    """Analyze ELF binary sections, symbols, and headers"""
    try:
        p = request.json or {}
        binary = p.get("binary", "")
        sections = p.get("sections", False)
        symbols = p.get("symbols", False)
        headers = p.get("headers", True)
        dynamic = p.get("dynamic", False)
        relocs = p.get("relocs", False)
        all_info = p.get("all", False)
        additional_args = p.get("additional_args", "")

        if not binary:
            return jsonify({"success": False, "error": "binary parameter required"}), 400

        cmd = "readelf"
        if all_info:
            cmd += " -a"
        else:
            if headers:
                cmd += " -h"
            if sections:
                cmd += " -S"
            if symbols:
                cmd += " -s"
            if dynamic:
                cmd += " -d"
            if relocs:
                cmd += " -r"
        if additional_args:
            cmd += f" {additional_args}"
        cmd += f" {_q(binary)}"

        logger.info(f"🦉 NightOwl readelf: {binary}")
        return jsonify(_exec(cmd))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── DISASSEMBLY ───────────────────────────────────────────

@tools_re_bp.route("/disassemble", methods=["POST"])
def disassemble():
    """Disassemble binary or specific function using objdump"""
    try:
        p = request.json or {}
        binary = p.get("binary", "")
        function = p.get("function", "")
        intel_syntax = p.get("intel_syntax", True)
        source = p.get("source", False)
        additional_args = p.get("additional_args", "")

        if not binary:
            return jsonify({"success": False, "error": "binary parameter required"}), 400

        cmd = "objdump -d"
        if intel_syntax:
            cmd += " -M intel"
        if source:
            cmd += " -S"
        if additional_args:
            cmd += f" {additional_args}"
        cmd += f" {_q(binary)}"

        if function:
            cmd += f" | sed -n '/<{function}>:/,/^$/p'"

        logger.info(f"🦉 NightOwl disassemble: {binary}" + (f" fn={function}" if function else ""))
        return jsonify(_exec(cmd))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── RUNTIME ANALYSIS ──────────────────────────────────────

@tools_re_bp.route("/strace", methods=["POST"])
def strace_trace():
    """Trace system calls of a binary"""
    try:
        p = request.json or {}
        binary = p.get("binary", "")
        args = p.get("args", "")
        follow_forks = p.get("follow_forks", False)
        filter_calls = p.get("filter_calls", "")
        summary = p.get("summary", False)
        additional_args = p.get("additional_args", "")

        if not binary:
            return jsonify({"success": False, "error": "binary parameter required"}), 400

        cmd = "timeout 30 strace"
        if follow_forks:
            cmd += " -f"
        if filter_calls:
            cmd += f" -e trace={filter_calls}"
        if summary:
            cmd += " -c"
        if additional_args:
            cmd += f" {additional_args}"
        cmd += f" {_q(binary)}"
        if args:
            cmd += f" {args}"

        logger.info(f"🦉 NightOwl strace: {binary}")
        return jsonify(_exec(cmd, timeout=60))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@tools_re_bp.route("/ltrace", methods=["POST"])
def ltrace_trace():
    """Trace library calls of a binary"""
    try:
        p = request.json or {}
        binary = p.get("binary", "")
        args = p.get("args", "")
        filter_calls = p.get("filter_calls", "")
        additional_args = p.get("additional_args", "")

        if not binary:
            return jsonify({"success": False, "error": "binary parameter required"}), 400

        cmd = "timeout 30 ltrace"
        if filter_calls:
            cmd += f" -e {filter_calls}"
        if additional_args:
            cmd += f" {additional_args}"
        cmd += f" {_q(binary)}"
        if args:
            cmd += f" {args}"

        logger.info(f"🦉 NightOwl ltrace: {binary}")
        return jsonify(_exec(cmd, timeout=60))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── PATTERN GENERATION ────────────────────────────────────

@tools_re_bp.route("/cyclic", methods=["POST"])
def cyclic_pattern():
    """Generate or find cyclic patterns for buffer overflow analysis"""
    try:
        p = request.json or {}
        action = p.get("action", "generate")  # generate or find
        length = p.get("length", 200)
        value = p.get("value", "")

        if action == "generate":
            cmd = 'python3 -c ' + chr(39) + f'from pwn import *; print(cyclic({length}).decode())' + chr(39)
            logger.info(f"🦉 NightOwl cyclic generate: {length} bytes")
        elif action == "find":
            if not value:
                return jsonify({"success": False, "error": "value required for find action"}), 400
            cmd = 'python3 -c ' + chr(39) + f'from pwn import *; print(cyclic_find({value}))' + chr(39)
            logger.info(f"🦉 NightOwl cyclic find: {value}")
        else:
            return jsonify({"success": False, "error": f"Unknown action: {action}"}), 400

        return jsonify(_exec(cmd))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── HEX ANALYSIS ──────────────────────────────────────────

@tools_re_bp.route("/hexdump", methods=["POST"])
def hexdump():
    """Hex dump of file or specific offset range"""
    try:
        p = request.json or {}
        path = p.get("path", "") or p.get("binary", "")
        offset = p.get("offset", 0)
        length = p.get("length", 256)
        additional_args = p.get("additional_args", "")

        if not path:
            return jsonify({"success": False, "error": "path parameter required"}), 400

        cmd = f"xxd -l {length}"
        if offset:
            cmd += f" -s {offset}"
        if additional_args:
            cmd += f" {additional_args}"
        cmd += f" {_q(path)}"

        logger.info(f"🦉 NightOwl hexdump: {path} @ offset={offset} len={length}")
        return jsonify(_exec(cmd))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ── COMPOSITE WORKFLOWS ──────────────────────────────────

@tools_re_bp.route("/full-analysis", methods=["POST"])
def full_analysis():
    """Run a complete RE analysis pipeline on a binary.
    Auto-detects format (ELF/PE/.NET/Mach-O) and runs the right toolchain.
    Combines: file, checksec/security, headers, strings (ASCII+UTF-16LE),
    symbols, functions, imports/PLT entries.
    """
    try:
        p = request.json or {}
        binary = p.get("binary", "")
        if not binary:
            return jsonify({"success": False, "error": "binary parameter required"}), 400

        fmt = _detect_format(binary)

        # Common prefix: file type and strings (both ASCII and UTF-16LE)
        strings_cmd = (
            f"echo '\\n════ INTERESTING STRINGS (ASCII) ════' && "
            f"strings -n 6 {_q(binary)} | "
            f"grep -iE 'flag|password|secret|key|admin|root|shell|exec|system|/bin|http|ftp' | head -30 && "
            f"echo '\\n════ INTERESTING STRINGS (UTF-16LE) ════' && "
            f"strings -n 6 -el {_q(binary)} | "
            f"grep -iE 'flag|password|secret|key|admin|root|shell|exec|system|http|ftp' | head -30"
        )

        if fmt == "elf":
            cmd = (
                f"echo '════ FILE TYPE ════' && file {_q(binary)} && "
                f"echo '\\n════ SECURITY ════' && checksec --file={_q(binary)} 2>/dev/null && "
                f"echo '\\n════ ELF HEADER ════' && readelf -h {_q(binary)} 2>/dev/null && "
                f"echo '\\n════ SECTIONS ════' && readelf -S {_q(binary)} 2>/dev/null && "
                f"echo '\\n════ DYNAMIC DEPS ════' && ldd {_q(binary)} 2>/dev/null && "
                f"echo '\\n════ SYMBOLS (top 50) ════' && nm -C {_q(binary)} 2>/dev/null | head -50 && "
                f"{strings_cmd} && "
                f"echo '\\n════ FUNCTIONS ════' && nm -C {_q(binary)} 2>/dev/null | grep ' T ' | head -40 && "
                f"echo '\\n════ PLT ENTRIES ════' && objdump -d -j .plt {_q(binary)} 2>/dev/null | "
                f"grep '<.*@plt>' | head -30"
            )
        elif fmt == "pe":
            cmd = (
                f"echo '════ FILE TYPE ════' && file {_q(binary)} && "
                f"echo '\\n════ PE INFO (rabin2) ════' && rabin2 -I {_q(binary)} 2>/dev/null && "
                f"echo '\\n════ PE SECTIONS ════' && objdump -h {_q(binary)} 2>/dev/null && "
                f"echo '\\n════ PE IMPORTS ════' && objdump -p {_q(binary)} 2>/dev/null | "
                f"grep -A2 'DLL Name\\|Import' | head -60 && "
                f"echo '\\n════ PE EXPORTS ════' && rabin2 -E {_q(binary)} 2>/dev/null | head -40 && "
                f"echo '\\n════ PE SYMBOLS ════' && rabin2 -s {_q(binary)} 2>/dev/null | head -50 && "
                f"{strings_cmd} && "
                f"echo '\\n════ PE FUNCTIONS ════' && rabin2 -qs {_q(binary)} 2>/dev/null | "
                f"grep -E 'func\\.|imp\\.' | head -40"
            )
        elif fmt == "dotnet":
            cmd = (
                f"echo '════ FILE TYPE ════' && file {_q(binary)} && "
                f"echo '\\n════ .NET ASSEMBLY INFO ════' && monodis --assembly {_q(binary)} 2>/dev/null && "
                f"echo '\\n════ .NET TYPES ════' && monodis --typedef {_q(binary)} 2>/dev/null | head -50 && "
                f"echo '\\n════ .NET METHODS ════' && monodis --method {_q(binary)} 2>/dev/null | head -50 && "
                f"echo '\\n════ .NET REFERENCES ════' && monodis --assemblyref {_q(binary)} 2>/dev/null && "
                f"echo '\\n════ .NET CIL (Main entry, first 60 lines) ════' && "
                f"monodis {_q(binary)} 2>/dev/null | head -60 && "
                f"{strings_cmd}"
            )
        elif fmt == "macho":
            cmd = (
                f"echo '════ FILE TYPE ════' && file {_q(binary)} && "
                f"echo '\\n════ MACH-O INFO ════' && rabin2 -I {_q(binary)} 2>/dev/null && "
                f"echo '\\n════ MACH-O SECTIONS ════' && rabin2 -S {_q(binary)} 2>/dev/null && "
                f"echo '\\n════ MACH-O IMPORTS ════' && rabin2 -i {_q(binary)} 2>/dev/null | head -50 && "
                f"echo '\\n════ MACH-O SYMBOLS ════' && rabin2 -s {_q(binary)} 2>/dev/null | head -50 && "
                f"{strings_cmd}"
            )
        else:
            # Generic fallback
            cmd = (
                f"echo '════ FILE TYPE ════' && file {_q(binary)} && "
                f"echo '\\n════ BINARY INFO (rabin2) ════' && rabin2 -I {_q(binary)} 2>/dev/null && "
                f"echo '\\n════ CHECKSEC ════' && checksec --file={_q(binary)} 2>/dev/null && "
                f"echo '\\n════ SECTIONS ════' && objdump -h {_q(binary)} 2>/dev/null && "
                f"echo '\\n════ SYMBOLS ════' && nm -C {_q(binary)} 2>/dev/null | head -50 && "
                f"{strings_cmd}"
            )

        logger.info(f"🦉 NightOwl FULL ANALYSIS [{fmt}]: {binary}")
        result = _exec(cmd, timeout=120)
        if isinstance(result, dict):
            result["detected_format"] = fmt
        return jsonify(result)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@tools_re_bp.route("/vuln-scan", methods=["POST"])
def vulnerability_scan():
    """Scan binary for common vulnerability patterns.
    Auto-detects format and adapts analysis accordingly.
    Checks: dangerous functions, format strings, stack canaries, ASLR hints,
    security properties (NX/DEP, ASLR, SafeSEH, CFG for PE).
    """
    try:
        p = request.json or {}
        binary = p.get("binary", "")
        if not binary:
            return jsonify({"success": False, "error": "binary parameter required"}), 400

        fmt = _detect_format(binary)

        if fmt == "elf":
            cmd = (
                f"echo '════ SECURITY PROPERTIES ════' && checksec --file={_q(binary)} 2>/dev/null && "
                f"echo '\\n════ DANGEROUS FUNCTIONS ════' && "
                f"objdump -d {_q(binary)} 2>/dev/null | "
                f"grep -E 'call.*<(gets|strcpy|strcat|sprintf|scanf|system|exec|popen)@plt>' && "
                f"echo '\\n════ FORMAT STRING CANDIDATES ════' && "
                f"objdump -d {_q(binary)} 2>/dev/null | "
                f"grep -B2 '<printf@plt>" + r"\|" + f"<fprintf@plt>" + r"\|" + f"<sprintf@plt>' | head -30 && "
                f"echo '\\n════ INTERESTING STRINGS ════' && "
                f"strings {_q(binary)} | grep -iE '/bin/sh|/bin/bash|flag|password|secret' && "
                f"echo '\\n════ INTERESTING STRINGS (UTF-16LE) ════' && "
                f"strings -el {_q(binary)} | grep -iE '/bin/sh|/bin/bash|flag|password|secret' && "
                f"echo '\\n════ GOT ENTRIES ════' && "
                f"objdump -R {_q(binary)} 2>/dev/null | head -30"
            )
        elif fmt in ("pe", "dotnet"):
            cmd = (
                f"echo '════ FILE FORMAT ════' && file {_q(binary)} && "
                f"echo '\\n════ PE SECURITY (rabin2) ════' && rabin2 -I {_q(binary)} 2>/dev/null && "
                f"echo '\\n════ PE IMPORTS (dangerous APIs) ════' && "
                f"rabin2 -i {_q(binary)} 2>/dev/null | "
                f"grep -iE 'strcpy|strcat|sprintf|gets|system|CreateProcess|ShellExecute|WinExec|LoadLibrary|VirtualAlloc|WriteProcessMemory' && "
                f"echo '\\n════ INTERESTING STRINGS ════' && "
                f"strings {_q(binary)} | grep -iE 'password|secret|key|admin|flag|cmd\\.exe|powershell' | head -30 && "
                f"echo '\\n════ INTERESTING STRINGS (UTF-16LE) ════' && "
                f"strings -el {_q(binary)} | grep -iE 'password|secret|key|admin|flag|cmd\\.exe|powershell' | head -30 && "
                f"echo '\\n════ PE SECTIONS (rwx check) ════' && "
                f"objdump -h {_q(binary)} 2>/dev/null"
            )
        else:
            cmd = (
                f"echo '════ FILE FORMAT ════' && file {_q(binary)} && "
                f"echo '\\n════ SECURITY INFO ════' && rabin2 -I {_q(binary)} 2>/dev/null && "
                f"echo '\\n════ CHECKSEC ════' && checksec --file={_q(binary)} 2>/dev/null && "
                f"echo '\\n════ INTERESTING STRINGS ════' && "
                f"strings {_q(binary)} | grep -iE 'password|secret|key|flag|/bin/sh|admin' | head -30 && "
                f"echo '\\n════ INTERESTING STRINGS (UTF-16LE) ════' && "
                f"strings -el {_q(binary)} | grep -iE 'password|secret|key|flag|/bin/sh|admin' | head -30"
            )

        logger.info(f"🦉 NightOwl VULN SCAN [{fmt}]: {binary}")
        result = _exec(cmd)
        if isinstance(result, dict):
            result["detected_format"] = fmt
        return jsonify(result)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@tools_re_bp.route("/help", methods=["GET"])
def re_help():
    """NightOwl RE Toolkit help and capabilities"""
    try:
        return jsonify({
            "toolkit": "NightOwl 🦉 Reverse Engineering Toolkit",
            "codename": "NightOwl",
            "tagline": "Sees what others can't in the dark of the binary",
            "version": "2.0.0",
            "supported_formats": ["ELF", "PE/COFF", "Mach-O", ".NET/CIL"],
            "features": [
                "Auto-detects binary format before analysis",
                "PE/COFF: imports, exports, sections, security flags via rabin2",
                ".NET/CIL: assembly info, types, methods, references via monodis",
                "Strings extraction: both ASCII and UTF-16LE",
                "ELF: full readelf/nm/checksec/objdump pipeline",
            ],
            "endpoints": {
                "/api/tools/re/identify": "Auto-detect format + composite identification (ELF/PE/.NET/Mach-O)",
                "/api/tools/re/file": "File type identification",
                "/api/tools/re/nm": "Symbol extraction with demangling",
                "/api/tools/re/readelf": "ELF section/header/symbol analysis",
                "/api/tools/re/disassemble": "Objdump disassembly with function targeting",
                "/api/tools/re/strace": "System call tracing",
                "/api/tools/re/ltrace": "Library call tracing",
                "/api/tools/re/cyclic": "Buffer overflow pattern generation & offset finding",
                "/api/tools/re/hexdump": "Hex dump with offset/length control",
                "/api/tools/re/full-analysis": "Complete RE pipeline — auto-detects format, runs full toolchain",
                "/api/tools/re/vuln-scan": "Binary vulnerability pattern scanning — format-aware",
            }
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
