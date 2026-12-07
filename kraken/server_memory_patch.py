#!/usr/bin/env python3
"""
Kraken AI Server Memory Patch - v4.6.1 "VoidSpectre"

This patch adds persistent memory capabilities to the Kraken server.
Apply this patch to enable credential management, requirement tracking,
and clarification collection.

Usage:
    from server_memory_patch import apply_memory_patch
    apply_memory_patch(app, config)

Author: Kraken AI Team
Version: 4.6.1 (Fixed)
"""

import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


def apply_memory_patch(app, config: Optional[Dict[str, Any]] = None):
    """
    Apply the memory patch to a Flask application.
    
    This function is idempotent - it won't double-register blueprints.
    
    Args:
        app: Flask application instance
        config: Optional configuration dictionary
    """
    config = config or {}
    
    # Initialize memory engine
    from core.persistent_memory import (
        PersistentMemoryEngine,
        PersistentMemoryConfig,
        init_memory_engine
    )
    
    memory_config = PersistentMemoryConfig(
        base_dir=config.get("memory_base_dir", "./memory"),
        encrypt_credentials=config.get("encrypt_credentials", True),
        auto_save_interval=config.get("auto_save_interval", 30)
    )
    
    memory_engine = init_memory_engine(memory_config)
    
    # Set memory engine in routes (don't register blueprint - it's already registered in kraken_server.py)
    from api.memory_routes import set_memory_engine
    set_memory_engine(memory_engine)
    
    # Store engine reference in app
    app.memory_engine = memory_engine
    
    logger.info("🧠 Memory patch applied successfully")
    logger.info(f"   - Memory base: {memory_config.base_dir}")
    logger.info(f"   - Credentials encrypted: {memory_config.encrypt_credentials}")
    
    return memory_engine


def apply_full_enhancement_patch(app, config: Optional[Dict[str, Any]] = None):
    """
    Apply both awareness and memory patches to a Flask application.
    
    This is the recommended method for full v4.6.1 functionality.
    
    Args:
        app: Flask application instance
        config: Optional configuration dictionary
    """
    config = config or {}
    
    engines = {}
    
    # Apply memory patch
    try:
        memory_engine = apply_memory_patch(app, config)
        engines["memory"] = memory_engine
        logger.info("✅ Memory engine initialized")
    except Exception as e:
        logger.error(f"❌ Failed to initialize memory engine: {e}")
    
    # Apply awareness patch
    try:
        from server_awareness_patch import apply_awareness_patch
        awareness_engine = apply_awareness_patch(app, config)
        engines["awareness"] = awareness_engine
        logger.info("✅ Awareness engine initialized")
    except Exception as e:
        logger.error(f"❌ Failed to initialize awareness engine: {e}")
    
    # Add unified status endpoint (with unique name to avoid conflicts)
    try:
        @app.route('/api/v461/status')
        def v461_status():
            """Get v4.6.1 system status"""
            from flask import jsonify
            
            status = {
                "version": "4.6.1",
                "codename": "VoidSpectre",
                "components": {}
            }
            
            if "memory" in engines:
                mem = engines["memory"]
                try:
                    status["components"]["memory"] = {
                        "available": True,
                        "credentials_count": len(mem.credentials.credentials),
                        "requirements_count": len(mem.requirements.requirements),
                        "pending_clarifications": len(mem.clarifications._pending_queue),
                        "memories_count": len(mem.memories.memories)
                    }
                except Exception:
                    status["components"]["memory"] = {"available": True, "details": "limited"}
            else:
                status["components"]["memory"] = {"available": False}
            
            if "awareness" in engines:
                aw = engines["awareness"]
                try:
                    status["components"]["awareness"] = {
                        "available": True,
                        "commands_tracked": len(aw.commands) if hasattr(aw, "commands") else 0,
                        "background_tasks": len(aw.background_monitor.tasks) if hasattr(aw, "background_monitor") and aw.background_monitor else 0
                    }
                except Exception:
                    status["components"]["awareness"] = {"available": True, "details": "limited"}
            else:
                status["components"]["awareness"] = {"available": False}
            
            return jsonify(status)
    except Exception as e:
        logger.debug(f"Status endpoint may already exist: {e}")
    
    logger.info("🚀 Full v4.6.1 enhancement patch applied")
    return engines
