"""
Kraken AI — Terminal Bridge MCP Tools (reference patch)
═══════════════════════════════════════════════════════

The two MCP tools that power the interactive-terminal pattern live in
``kraken_mcp.py`` already (see ``terminal_wait_for_prompt`` near the end of
``build_mcp``). This module keeps the reference copy of that snippet so it can
be re-applied to a freshly built ``kraken_mcp.py`` / ``kraken_mcp.py``.

It is a *valid importable module*: the snippet is stored as a string rather
than being left as bare indented code at module scope (which used to raise
``IndentationError`` as soon as anything imported this file).

Usage
-----
    from mcp_terminal_patch import TERMINAL_MCP_PATCH, apply_to

    print(TERMINAL_MCP_PATCH)              # copy/paste by hand
    apply_to("kraken_mcp.py")               # or insert it before `return mcp`
    apply_to("kraken_mcp.py", dry_run=True) # show what would change

The snippet is inserted immediately before the last ``    return mcp`` line,
which is where ``build_mcp()`` hands the FastMCP instance back.
"""

from __future__ import annotations

import shutil
from pathlib import Path

__all__ = ["TERMINAL_MCP_PATCH", "apply_to", "main"]

# ──────────────────────────────────────────────────────────────────────
# Paste this block inside build_mcp(), before `return mcp`.
# ──────────────────────────────────────────────────────────────────────

TERMINAL_MCP_PATCH = '''
    # ── Terminal Bridge Tools ────────────────────────────────────────────
    @mcp.tool()
    def terminal_wait_for_prompt(timeout: int = 120) -> str:
        """Wait for the next prompt from the interactive terminal.

        Call this tool to enter interactive terminal mode. It blocks until a user
        types a prompt in the Kraken terminal (./terminal.sh), then returns that
        prompt text for you to process.

        IMPORTANT WORKFLOW:
        1. Call this tool — it blocks until a terminal prompt arrives
        2. Process the returned prompt using your available tools
        3. Display results in the AI chat window
        4. Call this tool again to wait for the next prompt
        5. Repeat until you receive "__EXIT__" as the prompt

        This enables unlimited prompts from a terminal within a SINGLE
        conversation turn — zero additional API billing costs.

        Args:
            timeout: Max seconds to wait for a prompt (default 120, max 300)

        Returns:
            The user's prompt from the terminal, or timeout/exit status
        """
        logger.info(f"⏳ Waiting for terminal prompt (timeout={timeout}s)...")
        result = kraken_client.safe_get("api/terminal/wait", {"timeout": min(timeout, 300)})

        status = result.get("status", "error")

        if status == "prompt":
            prompt_text = result.get("prompt", "")
            prompt_id = result.get("prompt_id", "?")
            remaining = result.get("queue_remaining", 0)

            if prompt_text == "__EXIT__":
                return json.dumps({
                    "status": "exit",
                    "message": "Terminal session ended by user. Stop processing."
                })

            return json.dumps({
                "status": "prompt",
                "prompt_id": prompt_id,
                "prompt": prompt_text,
                "queue_remaining": remaining,
                "instruction": "Process this prompt using your tools, display results in the AI chat window, then call terminal_wait_for_prompt() again."
            })
        elif status == "timeout":
            return json.dumps({
                "status": "waiting",
                "message": f"No prompt received in {timeout}s. Call terminal_wait_for_prompt() again to keep waiting.",
            })
        else:
            return json.dumps({"status": "error", "details": result})

    @mcp.tool()
    def terminal_queue_status() -> str:
        """Check the interactive terminal queue status.

        Returns:
            Queue status with pending prompt counts
        """
        return json.dumps(kraken_client.safe_get("api/terminal/status"))

'''


def apply_to(target: str | Path, *, dry_run: bool = False) -> bool:
    """Insert TERMINAL_MCP_PATCH before the final `return mcp` in *target*.

    Returns True when the file was (or would be) modified, False when the file
    already contains the tools or cannot be patched.
    """
    path = Path(target)
    if not path.exists():
        print(f"✗ not found: {path}")
        return False

    text = path.read_text(encoding="utf-8")

    if "terminal_wait_for_prompt" in text:
        print(f"• already patched, skipping: {path}")
        return False

    marker = "\n    return mcp"
    idx = text.rfind(marker)
    if idx == -1:
        print(f"✗ no '    return mcp' found in {path} — patch manually")
        return False

    patched = text[:idx] + "\n" + TERMINAL_MCP_PATCH + text[idx:]

    if dry_run:
        print(f"• would insert {len(TERMINAL_MCP_PATCH.splitlines())} lines "
              f"before line {text[:idx].count(chr(10)) + 1} of {path}")
        return True

    shutil.copy2(path, str(path) + ".bak")
    path.write_text(patched, encoding="utf-8")
    print(f"✓ patched {path} (backup: {path}.bak)")
    return True


def main() -> int:
    import argparse
    import sys

    parser = argparse.ArgumentParser(
        description="Print or apply the terminal-bridge MCP tools patch.")
    parser.add_argument("target", nargs="?", help="MCP file to patch (e.g. kraken_mcp.py)")
    parser.add_argument("--dry-run", action="store_true", help="Report only, do not write")
    parser.add_argument("--print", dest="do_print", action="store_true",
                       help="Print the snippet to stdout and exit")
    args = parser.parse_args()

    if args.do_print or not args.target:
        sys.stdout.write(TERMINAL_MCP_PATCH)
        return 0

    return 0 if apply_to(args.target, dry_run=args.dry_run) else 1


if __name__ == "__main__":
    raise SystemExit(main())
