"""
Kraken AI v7.0 - Session Management API Routes

API endpoints for context persistence and session management.
"""

import os
import json
import logging
from datetime import datetime
from typing import Dict, Any, Optional
from flask import Blueprint, request, jsonify

# Import context persistence
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from core.context_persistence import (
    SessionManager, ContextConfig, SessionState
)
from core.task_logging import (
    TaskLogger, LogConfig, TaskStatus, LogLevel
)

logger = logging.getLogger(__name__)

# Create Blueprint
sessions_bp = Blueprint('sessions', __name__, url_prefix='/api/sessions')

# Global managers (initialized by init_app)
_session_manager: Optional[SessionManager] = None
_task_logger: Optional[TaskLogger] = None


def init_app(session_dir: str = "./sessions", log_dir: str = "./logs"):
    """Initialize session and logging managers."""
    global _session_manager, _task_logger
    
    # Create directories if they don't exist
    os.makedirs(session_dir, exist_ok=True)
    os.makedirs(log_dir, exist_ok=True)
    
    session_config = ContextConfig(base_dir=session_dir)
    log_config = LogConfig(base_dir=log_dir)
    
    _session_manager = SessionManager(session_config)
    _task_logger = TaskLogger(log_config)
    
    logger.info(f"✅ Session manager initialized (dir: {session_dir})")
    logger.info(f"✅ Task logger initialized (dir: {log_dir})")
    
    return _session_manager, _task_logger


def get_session_manager() -> Optional[SessionManager]:
    """Get the session manager instance."""
    return _session_manager


def get_task_logger() -> Optional[TaskLogger]:
    """Get the task logger instance."""
    return _task_logger


# ============================================================================
# SESSION ENDPOINTS
# ============================================================================

@sessions_bp.route('/create', methods=['POST'])
def create_session():
    """Create a new pentest session."""
    try:
        data = request.get_json() or {}
        target = data.get('target')
        objective = data.get('objective', 'comprehensive')
        metadata = data.get('metadata', {})
        
        if not _session_manager:
            return jsonify({
                'success': False,
                'error': 'Session manager not initialized'
            }), 500
        
        session = _session_manager.create_session(
            target=target,
            objective=objective
        )
        
        # Add any initial metadata
        if metadata:
            _session_manager.update_session(custom_data=metadata)
        
        logger.info(f"✅ Created session: {session.session_id} for target: {target}")
        
        return jsonify({
            'success': True,
            'session_id': session.session_id,
            'target': session.target,
            'objective': session.objective,
            'created_at': session.created_at
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to create session: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@sessions_bp.route('/current', methods=['GET'])
def get_current_session():
    """Get the current active session."""
    try:
        if not _session_manager:
            return jsonify({
                'success': False,
                'error': 'Session manager not initialized'
            }), 500
        
        session = _session_manager.current_session
        if not session:
            return jsonify({
                'success': False,
                'error': 'No active session'
            }), 404
        
        return jsonify({
            'success': True,
            'session': session.to_dict()
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to get current session: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@sessions_bp.route('/load/<session_id>', methods=['POST'])
def load_session(session_id: str):
    """Load/resume an existing session."""
    try:
        if not _session_manager:
            return jsonify({
                'success': False,
                'error': 'Session manager not initialized'
            }), 500
        
        session = _session_manager.load_session(session_id)
        if not session:
            return jsonify({
                'success': False,
                'error': f'Session not found: {session_id}'
            }), 404
        
        logger.info(f"✅ Loaded session: {session_id}")
        
        return jsonify({
            'success': True,
            'session': session.to_dict()
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to load session: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@sessions_bp.route('/list', methods=['GET'])
def list_sessions():
    """List all available sessions."""
    try:
        if not _session_manager:
            return jsonify({
                'success': False,
                'error': 'Session manager not initialized'
            }), 500
        
        sessions = _session_manager.list_sessions()
        
        return jsonify({
            'success': True,
            'count': len(sessions),
            'sessions': sessions
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to list sessions: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@sessions_bp.route('/save', methods=['POST'])
def save_session():
    """Save the current session."""
    try:
        if not _session_manager:
            return jsonify({
                'success': False,
                'error': 'Session manager not initialized'
            }), 500
        
        if not _session_manager.current_session:
            return jsonify({
                'success': False,
                'error': 'No active session to save'
            }), 404
        
        success = _session_manager.save_session()
        
        return jsonify({
            'success': success,
            'session_id': _session_manager.current_session.session_id if success else None
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to save session: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@sessions_bp.route('/delete/<session_id>', methods=['DELETE'])
def delete_session(session_id: str):
    """Delete a session."""
    try:
        if not _session_manager:
            return jsonify({
                'success': False,
                'error': 'Session manager not initialized'
            }), 500
        
        success = _session_manager.delete_session(session_id)
        
        if success:
            logger.info(f"✅ Deleted session: {session_id}")
        
        return jsonify({
            'success': success
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to delete session: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@sessions_bp.route('/update', methods=['POST'])
def update_session():
    """Update the current session with new data."""
    try:
        data = request.get_json() or {}
        
        if not _session_manager:
            return jsonify({
                'success': False,
                'error': 'Session manager not initialized'
            }), 500
        
        if not _session_manager.current_session:
            return jsonify({
                'success': False,
                'error': 'No active session'
            }), 404
        
        # Update session with provided data
        success = _session_manager.update_session(**data)
        
        return jsonify({
            'success': success
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to update session: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@sessions_bp.route('/finding', methods=['POST'])
def add_finding():
    """Add a security finding to the current session."""
    try:
        data = request.get_json() or {}
        
        if not _session_manager:
            return jsonify({
                'success': False,
                'error': 'Session manager not initialized'
            }), 500
        
        if not _session_manager.current_session:
            return jsonify({
                'success': False,
                'error': 'No active session'
            }), 404
        
        success = _session_manager.add_finding(data)
        
        return jsonify({
            'success': success,
            'findings_count': len(_session_manager.current_session.discovered_findings)
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to add finding: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@sessions_bp.route('/tool-execution', methods=['POST'])
def add_tool_execution():
    """Record a tool execution in the current session."""
    try:
        data = request.get_json() or {}
        tool = data.get('tool')
        result = data.get('result', {})
        
        if not tool:
            return jsonify({
                'success': False,
                'error': 'Tool name required'
            }), 400
        
        if not _session_manager:
            return jsonify({
                'success': False,
                'error': 'Session manager not initialized'
            }), 500
        
        if not _session_manager.current_session:
            return jsonify({
                'success': False,
                'error': 'No active session'
            }), 404
        
        success = _session_manager.add_tool_execution(tool, result)
        
        return jsonify({
            'success': success,
            'executions_count': len(_session_manager.current_session.tool_execution_history)
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to add tool execution: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# ============================================================================
# CHECKPOINT ENDPOINTS
# ============================================================================

@sessions_bp.route('/checkpoint', methods=['POST'])
def create_checkpoint():
    """Create a checkpoint for a long-running task."""
    try:
        data = request.get_json() or {}
        task_id = data.get('task_id')
        task_name = data.get('task_name')
        current_step = data.get('current_step', 0)
        total_steps = data.get('total_steps', 100)
        state_data = data.get('state_data', {})
        
        if not task_id or not task_name:
            return jsonify({
                'success': False,
                'error': 'task_id and task_name required'
            }), 400
        
        if not _session_manager or not _session_manager.checkpoints:
            return jsonify({
                'success': False,
                'error': 'Checkpoint manager not available'
            }), 500
        
        checkpoint = _session_manager.checkpoints.create_checkpoint(
            task_id=task_id,
            task_name=task_name,
            current_step=current_step,
            total_steps=total_steps,
            state_data=state_data
        )
        
        logger.info(f"✅ Created checkpoint: {checkpoint.checkpoint_id}")
        
        return jsonify({
            'success': True,
            'checkpoint_id': checkpoint.checkpoint_id,
            'progress_percent': checkpoint.progress_percent
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to create checkpoint: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@sessions_bp.route('/checkpoint/<task_id>/latest', methods=['GET'])
def get_latest_checkpoint(task_id: str):
    """Get the latest checkpoint for a task."""
    try:
        if not _session_manager or not _session_manager.checkpoints:
            return jsonify({
                'success': False,
                'error': 'Checkpoint manager not available'
            }), 500
        
        checkpoint = _session_manager.checkpoints.get_latest_checkpoint(task_id)
        
        if not checkpoint:
            return jsonify({
                'success': False,
                'error': f'No checkpoint found for task: {task_id}'
            }), 404
        
        return jsonify({
            'success': True,
            'checkpoint': checkpoint.to_dict()
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to get checkpoint: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# ============================================================================
# TASK LOGGING ENDPOINTS
# ============================================================================

@sessions_bp.route('/task/start', methods=['POST'])
def start_task():
    """Start logging for a new task."""
    try:
        data = request.get_json() or {}
        task_name = data.get('task_name')
        target = data.get('target')
        tool = data.get('tool')
        metadata = data.get('metadata', {})
        
        if not task_name:
            return jsonify({
                'success': False,
                'error': 'task_name required'
            }), 400
        
        if not _task_logger:
            return jsonify({
                'success': False,
                'error': 'Task logger not initialized'
            }), 500
        
        task = _task_logger.start_task(
            task_name=task_name,
            target=target,
            tool=tool,
            metadata=metadata
        )
        
        logger.info(f"✅ Started task: {task.task_id}")
        
        return jsonify({
            'success': True,
            'task_id': task.task_id,
            'task_name': task.task_name
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to start task: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@sessions_bp.route('/task/end', methods=['POST'])
def end_task():
    """End a task and record results."""
    try:
        data = request.get_json() or {}
        task_id = data.get('task_id')
        status = data.get('status', 'completed')
        result = data.get('result', {})
        error = data.get('error')
        
        if not _task_logger:
            return jsonify({
                'success': False,
                'error': 'Task logger not initialized'
            }), 500
        
        # Convert status string to enum
        status_enum = TaskStatus.COMPLETED if status == 'completed' else TaskStatus.FAILED
        
        # Build result_summary from result dict and error
        import json as _json
        if error:
            result_summary = f"Error: {error}"
        elif result:
            result_summary = _json.dumps(result) if isinstance(result, dict) else str(result)
        else:
            result_summary = None
        
        task = _task_logger.end_task(
            task_id=task_id,
            status=status_enum,
            result_summary=result_summary
        )
        
        if task:
            logger.info(f"✅ Ended task: {task_id} with status: {status}")
        
        return jsonify({
            'success': task is not None,
            'task_id': task_id
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to end task: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@sessions_bp.route('/task/log', methods=['POST'])
def log_message():
    """Log a message for the current task."""
    try:
        data = request.get_json() or {}
        message = data.get('message')
        level = data.get('level', 'info')
        task_id = data.get('task_id')
        extra_data = data.get('data', {})
        
        if not message:
            return jsonify({
                'success': False,
                'error': 'message required'
            }), 400
        
        if not _task_logger:
            return jsonify({
                'success': False,
                'error': 'Task logger not initialized'
            }), 500
        
        # Log based on level
        if level == 'debug':
            _task_logger.debug(message, task_id=task_id, details=extra_data)
        elif level == 'warning':
            _task_logger.warning(message, task_id=task_id, details=extra_data)
        elif level == 'error':
            _task_logger.error(message, task_id=task_id, details=extra_data)
        elif level == 'success':
            _task_logger.success(message, task_id=task_id, details=extra_data)
        elif level == 'critical':
            _task_logger.critical(message, task_id=task_id, details=extra_data)
        else:
            _task_logger.info(message, task_id=task_id, details=extra_data)
        
        return jsonify({
            'success': True
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to log message: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@sessions_bp.route('/logs/recent', methods=['GET'])
def get_recent_logs():
    """Get recent log entries."""
    try:
        count = request.args.get('count', 100, type=int)
        
        if not _task_logger:
            return jsonify({
                'success': False,
                'error': 'Task logger not initialized'
            }), 500
        
        entries = _task_logger.get_recent_entries(count=count)
        
        return jsonify({
            'success': True,
            'count': len(entries),
            'entries': [e.to_dict() for e in entries]
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to get logs: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@sessions_bp.route('/stats', methods=['GET'])
def get_statistics():
    """Get session and logging statistics."""
    try:
        stats = {
            'sessions': {},
            'tasks': {}
        }
        
        if _session_manager:
            sessions = _session_manager.list_sessions()
            total_findings = sum(len(s.get('discovered_findings', [])) for s in sessions)
            total_tools = sum(len(s.get('tool_execution_history', [])) for s in sessions)
            
            stats['sessions'] = {
                'total': len(sessions),
                'total_findings': total_findings,
                'total_tool_executions': total_tools,
                'current_session': _session_manager.current_session.session_id if _session_manager.current_session else None
            }
        
        if _task_logger:
            stats['tasks'] = _task_logger.get_statistics()
        
        return jsonify({
            'success': True,
            'stats': stats
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to get statistics: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@sessions_bp.route('/context-summary', methods=['GET'])
def get_context_summary():
    """Get a summary of the current session context for AI consumption."""
    try:
        if not _session_manager:
            return jsonify({
                'success': False,
                'error': 'Session manager not initialized'
            }), 500
        
        session = _session_manager.current_session
        if not session:
            return jsonify({
                'success': True,
                'summary': {
                    'has_session': False,
                    'message': 'No active session. Create one with /api/sessions/create'
                }
            })
        
        # Build context summary
        summary = {
            'has_session': True,
            'session_id': session.session_id,
            'target': session.target,
            'objective': session.objective,
            'current_phase': session.current_phase,
            'findings_count': len(session.discovered_findings),
            'tools_executed': len(session.tool_execution_history),
            'recent_findings': session.discovered_findings[-5:] if session.discovered_findings else [],
            'recent_tools': [
                {'tool': t.get('tool'), 'timestamp': t.get('timestamp')}
                for t in session.tool_execution_history[-5:]
            ] if session.tool_execution_history else [],
            'session_duration': None
        }
        
        # Calculate duration
        try:
            created = datetime.fromisoformat(session.created_at)
            duration = datetime.now() - created
            summary['session_duration'] = str(duration).split('.')[0]
        except Exception:
            pass
        
        return jsonify({
            'success': True,
            'summary': summary
        })
        
    except Exception as e:
        logger.error(f"❌ Failed to get context summary: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500
