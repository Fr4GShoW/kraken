"""
Kraken AI — Terminal Prompt Queue (Flask Blueprint)
══════════════════════════════════════════════════════════

Enables the "fire & forget" interactive terminal pattern:
  Terminal (user types prompts) ──HTTP POST──▶ /api/terminal/submit
  MCP tool (AI waits)           ──HTTP GET───▶ /api/terminal/wait   (long-poll)

This lets VS Code Copilot keep ONE conversation turn open while serving
unlimited prompts from a separate terminal — ZERO extra billing.

INTEGRATION:
  1. Copy this file to your Kraken project: api/routes/terminal_queue.py
  2. In kraken_server.py, add:
       from api.routes.terminal_queue import terminal_bp
       app.register_blueprint(terminal_bp)
  3. In kraken_mcp.py, add the terminal_wait_for_prompt MCP tool (see below)
"""

import logging
import threading
import time
import uuid
from collections import deque
from flask import Blueprint, request, jsonify

logger = logging.getLogger(__name__)

terminal_bp = Blueprint('terminal', __name__, url_prefix='/api/terminal')

# ── Shared state ──────────────────────────────────────────────────────────────
_prompt_queue: deque = deque()          # Prompts waiting for the AI
_prompt_event = threading.Event()       # Signals "new prompt available"
_session_active = False                 # Is there an active terminal session?
_lock = threading.Lock()


@terminal_bp.route('/submit', methods=['POST'])
def submit_prompt():
    """Terminal submits a prompt for the AI to process.

    POST /api/terminal/submit
    Body: {"prompt": "scan 10.10.10.1 with nmap"}
    """
    global _session_active
    data = request.get_json(force=True, silent=True) or {}
    prompt = data.get("prompt", "").strip()

    if not prompt:
        return jsonify({"success": False, "error": "Empty prompt"}), 400

    prompt_id = f"p_{uuid.uuid4().hex[:8]}"

    with _lock:
        _prompt_queue.append({
            "id": prompt_id,
            "prompt": prompt,
            "timestamp": time.time(),
        })
        _session_active = True
        _prompt_event.set()

    logger.info(f"📥 Terminal prompt queued: [{prompt_id}] {prompt[:80]}")
    return jsonify({
        "success": True,
        "prompt_id": prompt_id,
        "queue_depth": len(_prompt_queue),
        "message": "Prompt queued — AI will process it shortly",
    })


@terminal_bp.route('/wait', methods=['GET'])
def wait_for_prompt():
    """AI (MCP tool) calls this to BLOCK until a prompt arrives.

    GET /api/terminal/wait?timeout=120

    Long-poll: blocks up to `timeout` seconds.
    Returns the prompt text when one arrives, or {"status": "timeout"}.
    """
    timeout = request.args.get("timeout", 120, type=int)
    timeout = min(timeout, 300)  # Cap at 5 minutes

    _prompt_event.clear()
    got_prompt = False

    # Check if there's already a prompt in queue
    with _lock:
        if _prompt_queue:
            got_prompt = True

    if not got_prompt:
        logger.info(f"⏳ AI waiting for terminal prompt (timeout={timeout}s)...")
        got_prompt = _prompt_event.wait(timeout=timeout)

    if not got_prompt:
        with _lock:
            if _prompt_queue:
                got_prompt = True

    if got_prompt:
        with _lock:
            if _prompt_queue:
                item = _prompt_queue.popleft()
                if not _prompt_queue:
                    _prompt_event.clear()
                logger.info(f"📤 Delivering prompt to AI: [{item['id']}] {item['prompt'][:80]}")
                return jsonify({
                    "status": "prompt",
                    "prompt_id": item["id"],
                    "prompt": item["prompt"],
                    "timestamp": item["timestamp"],
                    "queue_remaining": len(_prompt_queue),
                })

    return jsonify({
        "status": "timeout",
        "message": f"No prompt received within {timeout}s",
        "queue_depth": len(_prompt_queue),
    })


@terminal_bp.route('/status', methods=['GET'])
def queue_status():
    """Check queue status."""
    with _lock:
        return jsonify({
            "session_active": _session_active,
            "prompts_pending": len(_prompt_queue),
        })


@terminal_bp.route('/end', methods=['POST'])
def end_session():
    """End the terminal session."""
    global _session_active
    with _lock:
        _session_active = False
        _prompt_queue.append({
            "id": "EXIT",
            "prompt": "__EXIT__",
            "timestamp": time.time(),
        })
        _prompt_event.set()
    logger.info("🛑 Terminal session ended")
    return jsonify({"success": True, "message": "Terminal session ended"})
