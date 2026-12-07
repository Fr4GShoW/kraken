"""
Kraken AI v4.6.1 - Server Patch for Session Integration

This file patches the existing kraken_server.py to add session management.
Import this module after the server is initialized to enable v4.6.1 features.

Usage in kraken_server.py:
    # After all blueprints are registered, add:
    from server_session_patch import apply_session_patch
    apply_session_patch(app)
"""

import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)

# Global session managers
_session_manager = None
_task_logger = None


def apply_session_patch(app, session_dir: str = "./sessions", log_dir: str = "./logs"):
    """
    Apply the v7.0 session management patch to the Flask app.
    
    Args:
        app: Flask application instance
        session_dir: Directory for session storage
        log_dir: Directory for task logs
    """
    global _session_manager, _task_logger
    
    try:
        # Import the session routes
        from api.routes.sessions import sessions_bp, init_app as init_sessions
        
        # Initialize session management
        _session_manager, _task_logger = init_sessions(session_dir, log_dir)
        
        # Register the blueprint
        app.register_blueprint(sessions_bp)
        
        logger.info(f"✅ v4.6.1 Session Management Patch Applied")
        logger.info(f"   📁 Sessions: {session_dir}")
        logger.info(f"   📝 Logs: {log_dir}")
        
        # Add middleware to auto-track tool executions
        @app.after_request
        def track_tool_execution(response):
            """Automatically track tool executions in the current session."""
            try:
                if _session_manager and _session_manager.current_session:
                    # Check if this was a tool execution
                    if '/api/tools/' in str(request.path):
                        tool_name = request.path.split('/api/tools/')[-1].split('/')[0]
                        
                        # Try to extract result summary
                        result_summary = {}
                        if response.is_json:
                            try:
                                data = response.get_json()
                                if data:
                                    result_summary = {
                                        'success': data.get('success', False),
                                        'has_result': 'result' in data
                                    }
                            except Exception:
                                pass
                        
                        # Record the execution
                        _session_manager.add_tool_execution(tool_name, result_summary)
            except Exception as e:
                # Don't break the response if tracking fails
                logger.debug(f"Tool tracking failed: {e}")
            
            return response
        
        return True
        
    except ImportError as e:
        logger.warning(f"⚠️  Session management not available: {e}")
        return False
    except Exception as e:
        logger.error(f"❌ Failed to apply session patch: {e}")
        return False


def get_session_manager():
    """Get the global session manager."""
    return _session_manager


def get_task_logger():
    """Get the global task logger."""
    return _task_logger


# Make request available for the middleware
from flask import request
