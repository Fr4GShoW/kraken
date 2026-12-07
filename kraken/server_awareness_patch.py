"""
Kraken AI v4.6.1 - Server Awareness Patch (Fixed)

This module patches the server to integrate the Command Awareness Engine.
Apply this patch after server startup.

CRITICAL FIX (v4.6.1):
The patch now properly updates ALL route modules that received execute_command
references before this patch was applied.

Usage:
    from server_awareness_patch import apply_awareness_patch
    apply_awareness_patch(app)
"""

import logging
from typing import Optional, Dict, Any
from flask import Flask

logger = logging.getLogger(__name__)


def apply_awareness_patch(app: Flask, config: Optional[Dict[str, Any]] = None, start_monitor: bool = True) -> bool:
    """
    Apply awareness engine patch to Flask server.
    
    Args:
        app: Flask application instance
        config: Optional configuration dictionary
        start_monitor: Whether to start the background task monitor
        
    Returns:
        True if patch applied successfully
    """
    config = config or {}
    
    try:
        # Initialize awareness engine
        from core.awareness_engine import (
            init_awareness_engine,
            AwarenessConfig,
            get_awareness_engine
        )
        
        # Create config with server paths
        awareness_config = AwarenessConfig(
            base_dir=config.get("awareness_base_dir", "./awareness"),
            max_command_history=config.get("max_command_history", 10000),
            max_background_tasks=100,
            background_check_interval=2.0,
            result_analysis_enabled=True,
            auto_backtrack_enabled=True,
            correlation_window_seconds=300,
            persist_on_shutdown=True
        )
        
        # Initialize engine
        engine = init_awareness_engine(awareness_config)
        
        # Start monitoring if requested
        if start_monitor:
            engine.start()
        
        # Register API routes
        from api.awareness_routes import register_awareness_routes
        register_awareness_routes(app, engine)
        
        # CRITICAL: Patch the execute_command function EVERYWHERE
        patch_execute_command_globally(engine)
        
        logger.info("✅ execute_command patched with awareness tracking")
        logger.info("✅ Awareness engine patch applied successfully")
        return engine
        
    except Exception as e:
        logger.error(f"❌ Failed to apply awareness patch: {e}")
        import traceback
        traceback.print_exc()
        return None


def patch_execute_command_globally(engine):
    """
    Patch the execute_command function GLOBALLY across all modules.
    
    This is critical because route modules store references to execute_command
    at import time, before this patch runs.
    """
    try:
        from core.aware_command_executor import AwareCommandExecutor
        from core import execution
        
        # Create the aware execute_command function
        def aware_execute_command(command: str, use_cache: bool = True, **kwargs) -> dict:
            """Execute command with awareness tracking"""
            executor = AwareCommandExecutor(
                command=command,
                timeout=kwargs.get('timeout', 300),
                awareness_engine=engine
            )
            return executor.execute()
        
        # 1. Patch the core.execution module
        execution.execute_command = aware_execute_command
        
        # 2. Patch ALL route modules that may have captured the reference
        route_modules_to_patch = [
            'api.routes.core',
            'api.routes.ai',
            'api.routes.tools_cloud',
            'api.routes.tools_web',
            'api.routes.tools_web_advanced',
            'api.routes.tools_network',
            'api.routes.tools_exploit',
            'api.routes.tools_binary',
            'api.routes.tools_api',
            'api.routes.tools_parameters',
            'api.routes.tools_forensics',
            'api.routes.python_env',
        ]
        
        import sys
        patched_count = 0
        
        for module_name in route_modules_to_patch:
            if module_name in sys.modules:
                module = sys.modules[module_name]
                # Patch public execute_command references
                if hasattr(module, 'execute_command'):
                    setattr(module, 'execute_command', aware_execute_command)
                    patched_count += 1
                    logger.debug(f"   ✓ Patched {module_name}.execute_command")
                # Patch private _execute_command references (core.py, tools_network.py)
                if hasattr(module, '_execute_command'):
                    setattr(module, '_execute_command', aware_execute_command)
                    patched_count += 1
                    logger.debug(f"   ✓ Patched {module_name}._execute_command")
        
        logger.info(f"✅ Patched execute_command in {patched_count} route modules")
        
        # 3. Store reference in app for other components to use
        from flask import current_app
        try:
            current_app.aware_execute_command = aware_execute_command
        except RuntimeError:
            # Outside application context - this is fine during startup
            pass
        
    except Exception as e:
        logger.error(f"⚠️ Could not patch execute_command globally: {e}")
        import traceback
        traceback.print_exc()


def get_awareness_tools_for_mcp():
    """
    Get the awareness extension function for MCP integration.
    
    Returns:
        The extend_mcp_with_awareness function
    """
    from mcp_awareness_extension import extend_mcp_with_awareness
    return extend_mcp_with_awareness
