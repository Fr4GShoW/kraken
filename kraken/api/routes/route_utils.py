"""
Route Utilities - v4.6.1 "VoidSpectre"

Shared utilities for API routes with bulletproof dependency management.
"""

import logging
from typing import Callable, Optional, Dict, Any
from functools import wraps
from flask import jsonify

logger = logging.getLogger(__name__)


class DependencyManager:
    """Manages dependencies for route modules with fallback support"""
    
    _execute_command: Optional[Callable] = None
    _execute_command_with_recovery: Optional[Callable] = None
    _fallback_loaded = False
    
    @classmethod
    def set_execute_command(cls, func: Callable):
        """Set the execute_command function"""
        cls._execute_command = func
    
    @classmethod
    def set_execute_command_with_recovery(cls, func: Callable):
        """Set the execute_command_with_recovery function"""
        cls._execute_command_with_recovery = func
    
    @classmethod
    def get_execute_command(cls) -> Optional[Callable]:
        """Get execute_command with fallback import"""
        if cls._execute_command is not None:
            return cls._execute_command
        
        if not cls._fallback_loaded:
            cls._fallback_loaded = True
            try:
                from core.execution import execute_command
                cls._execute_command = execute_command
                logger.info("✅ execute_command loaded via fallback")
            except ImportError as e:
                logger.error(f"❌ Could not import execute_command: {e}")
        
        return cls._execute_command
    
    @classmethod
    def get_execute_command_with_recovery(cls) -> Optional[Callable]:
        """Get execute_command_with_recovery with fallback import"""
        if cls._execute_command_with_recovery is not None:
            return cls._execute_command_with_recovery
        
        try:
            from core.execution import execute_command_with_recovery
            cls._execute_command_with_recovery = execute_command_with_recovery
            logger.info("✅ execute_command_with_recovery loaded via fallback")
        except ImportError as e:
            logger.error(f"❌ Could not import execute_command_with_recovery: {e}")
        
        return cls._execute_command_with_recovery


def require_execute_command(func):
    """
    Decorator that ensures execute_command is available before running a route.
    Returns a 503 error if not available.
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        exec_cmd = DependencyManager.get_execute_command()
        if exec_cmd is None:
            logger.error(f"❌ execute_command not available for {func.__name__}")
            return jsonify({
                "success": False,
                "error": "Command execution is not available",
                "hint": "Server may need restart - execute_command not initialized"
            }), 503
        return func(*args, **kwargs)
    return wrapper


def safe_execute_command(command: str, use_cache: bool = True) -> Dict[str, Any]:
    """
    Safely execute a command with proper error handling.
    Returns error dict if execute_command is not available.
    """
    exec_cmd = DependencyManager.get_execute_command()
    
    if exec_cmd is None:
        return {
            "success": False,
            "error": "Command execution is not available",
            "stdout": "",
            "stderr": "execute_command function not initialized"
        }
    
    try:
        return exec_cmd(command, use_cache=use_cache)
    except Exception as e:
        logger.error(f"❌ Command execution failed: {e}")
        return {
            "success": False,
            "error": str(e),
            "stdout": "",
            "stderr": str(e)
        }


def safe_execute_with_recovery(tool_name: str, command: str, parameters: Dict = None,
                               use_cache: bool = True, max_attempts: int = 3) -> Dict[str, Any]:
    """
    Safely execute a command with recovery, with proper error handling.
    """
    exec_cmd = DependencyManager.get_execute_command_with_recovery()
    
    if exec_cmd is None:
        # Fall back to regular execute
        logger.warning(f"⚠️ execute_command_with_recovery not available, using regular execute")
        return safe_execute_command(command, use_cache)
    
    try:
        return exec_cmd(tool_name, command, parameters, use_cache, max_attempts)
    except Exception as e:
        logger.error(f"❌ Command execution with recovery failed: {e}")
        return {
            "success": False,
            "error": str(e),
            "stdout": "",
            "stderr": str(e)
        }
