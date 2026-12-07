"""
Kraken AI v4.6.1 - Awareness API Routes

Flask API routes for the Command Awareness Engine.
These routes provide REST API access to awareness functionality.

Usage:
    from api.awareness_routes import register_awareness_routes
    register_awareness_routes(app, awareness_engine)
"""

import logging
from flask import Blueprint, request, jsonify
from typing import Dict, Any, Optional
from core.awareness_engine import (
    CommandAwarenessEngine,
    CommandStatus,
    get_awareness_engine
)

logger = logging.getLogger(__name__)

# Create blueprint
awareness_bp = Blueprint('awareness', __name__, url_prefix='/api/awareness')


def register_awareness_routes(app, awareness_engine: Optional[CommandAwarenessEngine] = None):
    """
    Register awareness routes with Flask app.
    
    Args:
        app: Flask application instance
        awareness_engine: CommandAwarenessEngine instance (uses global if not provided)
    """
    
    # Use global engine if not provided
    engine = awareness_engine or get_awareness_engine()
    
    # =========================================================================
    # STATE AND CONTEXT
    # =========================================================================
    
    @awareness_bp.route('/state', methods=['GET'])
    def get_awareness_state():
        """Get complete awareness state"""
        try:
            state = engine.get_full_awareness()
            return jsonify({
                "success": True,
                "awareness": state
            })
        except Exception as e:
            logger.error(f"Error getting awareness state: {e}")
            return jsonify({
                "success": False,
                "error": str(e)
            }), 500
    
    @awareness_bp.route('/context', methods=['GET'])
    def get_context():
        """Get current context"""
        try:
            context = engine.get_context()
            return jsonify({
                "success": True,
                "context": context
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    @awareness_bp.route('/context', methods=['POST'])
    def set_context():
        """Set awareness context"""
        try:
            data = request.get_json() or {}
            engine.set_context(
                session_id=data.get("session_id"),
                target=data.get("target")
            )
            return jsonify({
                "success": True,
                "context": engine.get_context()
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    @awareness_bp.route('/statistics', methods=['GET'])
    def get_statistics():
        """Get awareness statistics"""
        try:
            stats = engine.get_statistics()
            return jsonify({
                "success": True,
                "statistics": stats
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    @awareness_bp.route('/report', methods=['GET'])
    def generate_report():
        """Generate awareness report"""
        try:
            report = engine.generate_report()
            return jsonify({
                "success": True,
                "report": report
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    # =========================================================================
    # COMMAND QUERIES
    # =========================================================================
    
    @awareness_bp.route('/commands/recent', methods=['GET'])
    def get_recent_commands():
        """Get recent commands"""
        try:
            count = request.args.get('count', 20, type=int)
            commands = engine.get_recent_commands(count)
            return jsonify({
                "success": True,
                "commands": [cmd.to_dict() for cmd in commands],
                "count": len(commands)
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    @awareness_bp.route('/command/<command_id>', methods=['GET'])
    def get_command(command_id: str):
        """Get specific command details"""
        try:
            command = engine.get_command(command_id)
            if command:
                return jsonify({
                    "success": True,
                    "command": command.to_dict()
                })
            else:
                return jsonify({
                    "success": False,
                    "error": f"Command not found: {command_id}"
                }), 404
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    @awareness_bp.route('/commands/search', methods=['POST'])
    def search_commands():
        """Search commands"""
        try:
            data = request.get_json() or {}
            query = data.get("query", "")
            limit = data.get("limit", 50)
            
            if not query:
                return jsonify({
                    "success": False,
                    "error": "Query required"
                }), 400
            
            commands = engine.search_commands(query)[:limit]
            return jsonify({
                "success": True,
                "commands": [cmd.to_dict() for cmd in commands],
                "count": len(commands)
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    @awareness_bp.route('/commands/by-tool/<tool>', methods=['GET'])
    def get_commands_by_tool(tool: str):
        """Get commands by tool"""
        try:
            commands = engine.get_commands_by_tool(tool)
            return jsonify({
                "success": True,
                "commands": [cmd.to_dict() for cmd in commands],
                "count": len(commands)
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    @awareness_bp.route('/commands/by-target/<path:target>', methods=['GET'])
    def get_commands_by_target(target: str):
        """Get commands by target"""
        try:
            commands = engine.get_commands_by_target(target)
            return jsonify({
                "success": True,
                "commands": [cmd.to_dict() for cmd in commands],
                "count": len(commands)
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    @awareness_bp.route('/commands/failed', methods=['GET'])
    def get_failed_commands():
        """Get failed commands"""
        try:
            limit = request.args.get('limit', 10, type=int)
            commands = engine.get_failed_commands()[:limit]
            return jsonify({
                "success": True,
                "commands": [cmd.to_dict() for cmd in commands],
                "count": len(commands)
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    # =========================================================================
    # BACKGROUND TASKS
    # =========================================================================
    
    @awareness_bp.route('/background-tasks', methods=['GET'])
    def get_background_tasks():
        """Get all background tasks"""
        try:
            tasks = engine.background_monitor.get_all_tasks()
            return jsonify({
                "success": True,
                "tasks": [t.to_dict() for t in tasks],
                "count": len(tasks)
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    @awareness_bp.route('/background-tasks/<task_id>', methods=['GET'])
    def get_background_task(task_id: str):
        """Get specific background task"""
        try:
            task = engine.background_monitor.get_task(task_id)
            if task:
                return jsonify({
                    "success": True,
                    "task": task.to_dict()
                })
            else:
                return jsonify({
                    "success": False,
                    "error": f"Task not found: {task_id}"
                }), 404
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    @awareness_bp.route('/background-tasks/wait', methods=['POST'])
    def wait_for_task():
        """Wait for a background task to complete"""
        try:
            data = request.get_json() or {}
            task_id = data.get("task_id")
            timeout = data.get("timeout", 300)
            
            if not task_id:
                return jsonify({
                    "success": False,
                    "error": "task_id required"
                }), 400
            
            task = engine.wait_for_background_task(task_id, timeout)
            if task:
                return jsonify({
                    "success": True,
                    "task": task.to_dict()
                })
            else:
                return jsonify({
                    "success": False,
                    "error": f"Task not found or timed out: {task_id}"
                }), 404
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    # =========================================================================
    # BACKTRACKING
    # =========================================================================
    
    @awareness_bp.route('/backtracks/pending', methods=['GET'])
    def get_pending_backtracks():
        """Get pending backtrack actions"""
        try:
            backtracks = engine.backtrack_engine.get_pending_backtracks()
            return jsonify({
                "success": True,
                "backtracks": [b.to_dict() for b in backtracks],
                "count": len(backtracks)
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    @awareness_bp.route('/backtracks/execute/<action_id>', methods=['POST'])
    def execute_backtrack(action_id: str):
        """Execute a backtrack action"""
        try:
            # Find the backtrack action
            backtracks = engine.backtrack_engine.get_pending_backtracks()
            action = None
            for b in backtracks:
                if b.action_id == action_id:
                    action = b
                    break
            
            if not action:
                return jsonify({
                    "success": False,
                    "error": f"Backtrack action not found: {action_id}"
                }), 404
            
            # Execute the new command
            from core.execution import execute_command
            result = execute_command(action.new_command)
            
            # Record the command
            new_command_id = engine.record_command_start(
                command=action.new_command,
                tool=engine.get_command(action.original_command_id).tool,
                target=engine.get_command(action.original_command_id).target,
                metadata={"backtrack_from": action.original_command_id}
            )
            
            engine.record_command_complete(
                new_command_id,
                result.get("return_code", -1),
                stdout=result.get("stdout", ""),
                stderr=result.get("stderr", ""),
                execution_time=result.get("execution_time", 0)
            )
            
            # Mark backtrack as executed
            action.executed = True
            action.executed_at = engine.get_command(new_command_id).completed_at
            action.result_command_id = new_command_id
            
            return jsonify({
                "success": True,
                "new_command_id": new_command_id,
                "result": result
            })
            
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    # =========================================================================
    # INSIGHTS AND ANALYSIS
    # =========================================================================
    
    @awareness_bp.route('/insights', methods=['GET'])
    def get_recent_insights():
        """Get insights from recent commands"""
        try:
            recent_commands = engine.get_recent_commands(20)
            all_insights = []
            for cmd in recent_commands:
                for insight in cmd.insights:
                    all_insights.append({
                        "command_id": cmd.command_id,
                        "tool": cmd.tool,
                        "insight": insight
                    })
            
            return jsonify({
                "success": True,
                "insights": all_insights[:50]
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    @awareness_bp.route('/insights/<command_id>', methods=['GET'])
    def get_command_insights(command_id: str):
        """Get insights for specific command"""
        try:
            command = engine.get_command(command_id)
            if not command:
                return jsonify({
                    "success": False,
                    "error": f"Command not found: {command_id}"
                }), 404
            
            return jsonify({
                "success": True,
                "command_id": command_id,
                "insights": command.insights
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    @awareness_bp.route('/suggestions/<command_id>', methods=['GET'])
    def get_follow_up_suggestions(command_id: str):
        """Get follow-up suggestions for a command"""
        try:
            command = engine.get_command(command_id)
            if not command:
                return jsonify({
                    "success": False,
                    "error": f"Command not found: {command_id}"
                }), 404
            
            suggestions = engine.result_analyzer.suggest_follow_up(command)
            return jsonify({
                "success": True,
                "command_id": command_id,
                "suggestions": [
                    {
                        "tool": s["tool"],
                        "reason": s["reason"],
                        "priority": s["priority"].value
                    }
                    for s in suggestions
                ]
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    @awareness_bp.route('/correlation/<command_id>', methods=['GET'])
    def get_command_correlation(command_id: str):
        """Get correlated commands"""
        try:
            related_ids = engine.correlation_engine.get_related_commands(command_id)
            related_commands = []
            for cid in related_ids[:20]:
                cmd = engine.get_command(cid)
                if cmd:
                    related_commands.append({
                        "command_id": cmd.command_id,
                        "tool": cmd.tool,
                        "target": cmd.target,
                        "status": cmd.status.value
                    })
            
            return jsonify({
                "success": True,
                "command_id": command_id,
                "related_commands": related_commands
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    # =========================================================================
    # COMMAND TRACKING (Internal use)
    # =========================================================================
    
    @awareness_bp.route('/track/start', methods=['POST'])
    def track_command_start():
        """Track command start (used internally by command executor)"""
        try:
            data = request.get_json() or {}
            
            command_id = engine.record_command_start(
                command=data.get("command", ""),
                tool=data.get("tool", "unknown"),
                target=data.get("target"),
                pid=data.get("pid"),
                is_background=data.get("is_background", False),
                parent_task_id=data.get("parent_task_id"),
                tags=data.get("tags", []),
                metadata=data.get("metadata", {})
            )
            
            return jsonify({
                "success": True,
                "command_id": command_id
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    @awareness_bp.route('/track/complete', methods=['POST'])
    def track_command_complete():
        """Track command completion (used internally by command executor)"""
        try:
            data = request.get_json() or {}
            command_id = data.get("command_id")
            
            if not command_id:
                return jsonify({
                    "success": False,
                    "error": "command_id required"
                }), 400
            
            record = engine.record_command_complete(
                command_id=command_id,
                return_code=data.get("return_code", -1),
                stdout=data.get("stdout", ""),
                stderr=data.get("stderr", ""),
                execution_time=data.get("execution_time")
            )
            
            return jsonify({
                "success": True,
                "command": record.to_dict()
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    
    # Register blueprint
    app.register_blueprint(awareness_bp)
    logger.info("✅ Awareness API routes registered")
    
    return awareness_bp
