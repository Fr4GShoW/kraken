#!/usr/bin/env python3
"""
Kraken AI - Memory API Routes v4.6.1 "VoidSpectre"

API endpoints for persistent memory operations.

Author: Kraken AI Team
Version: 4.6.1
"""

import logging
from flask import Blueprint, request, jsonify
from typing import Optional

logger = logging.getLogger(__name__)

# Create blueprint
memory_bp = Blueprint('memory', __name__, url_prefix='/api/v1/memory')

# Global reference to memory engine (set during init)
_memory_engine = None
_initialized = False


def init_memory_routes(app=None, memory_engine=None):
    """
    Initialize memory routes with the Flask app.
    
    Args:
        app: Flask application instance (optional - only needed if not already registered)
        memory_engine: PersistentMemoryEngine instance (optional, will create if not provided)
    
    Returns:
        PersistentMemoryEngine instance
    """
    global _memory_engine, _initialized
    
    if memory_engine is None:
        try:
            from core.persistent_memory import PersistentMemoryEngine
            _memory_engine = PersistentMemoryEngine()
            logger.info("Created PersistentMemoryEngine for memory routes")
        except Exception as e:
            logger.error(f"Failed to create memory engine: {e}")
            _memory_engine = None
    else:
        _memory_engine = memory_engine
    
    # Only register blueprint if app is provided AND not already registered
    if app is not None and not _initialized:
        # Check if blueprint is already registered
        if 'memory' not in app.blueprints:
            try:
                app.register_blueprint(memory_bp)
                logger.info("Memory routes initialized (blueprint registered)")
            except Exception as e:
                logger.debug(f"Blueprint already registered or error: {e}")
        else:
            logger.debug("Memory blueprint already registered, skipping")
        _initialized = True
    elif app is None:
        logger.debug("Memory engine set without app (blueprint registered separately)")
    
    return _memory_engine


def get_memory_engine():
    """Get the memory engine instance."""
    global _memory_engine
    if _memory_engine is None:
        try:
            from core.persistent_memory import PersistentMemoryEngine
            _memory_engine = PersistentMemoryEngine()
        except Exception as e:
            logger.error(f"Failed to create memory engine: {e}")
    return _memory_engine


def set_memory_engine(engine):
    """Set the memory engine instance (used by server patches)."""
    global _memory_engine
    _memory_engine = engine
    return engine


# ============================================================================
# CREDENTIAL ENDPOINTS
# ============================================================================

@memory_bp.route('/credentials', methods=['POST'])
def store_credential():
    """Store a new credential."""
    try:
        engine = get_memory_engine()
        if not engine:
            return jsonify({"success": False, "error": "Memory engine not available"}), 500
        
        data = request.get_json() or {}
        
        resource = data.get('resource')
        if not resource:
            return jsonify({"success": False, "error": "Resource name required"}), 400
        
        credential_id = engine.credentials.store_credential(
            resource=resource,
            credential_type=data.get('credential_type', 'password'),
            username=data.get('username', ''),
            password=data.get('password', ''),
            api_key=data.get('api_key', ''),
            token=data.get('token', ''),
            description=data.get('description', ''),
            tags=data.get('tags', [])
        )
        
        return jsonify({
            "success": True,
            "credential_id": credential_id,
            "message": f"Credential stored for {resource}"
        })
    except Exception as e:
        logger.error(f"Error storing credential: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@memory_bp.route('/credentials', methods=['GET'])
def get_credentials():
    """Get stored credentials."""
    try:
        engine = get_memory_engine()
        if not engine:
            return jsonify({"success": False, "error": "Memory engine not available"}), 500
        
        resource = request.args.get('resource', '')
        credential_type = request.args.get('credential_type', '')
        
        if resource:
            cred = engine.credentials.get_credentials_for_resource(resource)
            if cred:
                return jsonify({"success": True, "credential": cred})
            else:
                return jsonify({"success": False, "error": "Credential not found"}), 404
        else:
            creds = engine.credentials.list_all_credentials()
            return jsonify({"success": True, "credentials": creds})
    except Exception as e:
        logger.error(f"Error getting credentials: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@memory_bp.route('/credentials/list', methods=['GET'])
def list_credentials():
    """List all credentials (metadata only)."""
    try:
        engine = get_memory_engine()
        if not engine:
            return jsonify({"success": False, "error": "Memory engine not available"}), 500
        
        creds = engine.credentials.list_all_credentials()
        return jsonify({"success": True, "credentials": creds})
    except Exception as e:
        logger.error(f"Error listing credentials: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@memory_bp.route('/credentials/delete', methods=['POST'])
def delete_credential():
    """Delete a credential."""
    try:
        engine = get_memory_engine()
        if not engine:
            return jsonify({"success": False, "error": "Memory engine not available"}), 500
        
        data = request.get_json() or {}
        credential_id = data.get('credential_id')
        
        if not credential_id:
            return jsonify({"success": False, "error": "credential_id required"}), 400
        
        result = engine.credentials.delete_credential(credential_id)
        return jsonify({"success": result})
    except Exception as e:
        logger.error(f"Error deleting credential: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# ============================================================================
# REQUIREMENT ENDPOINTS
# ============================================================================

@memory_bp.route('/requirements', methods=['POST'])
def add_requirement():
    """Add a new requirement."""
    try:
        engine = get_memory_engine()
        if not engine:
            return jsonify({"success": False, "error": "Memory engine not available"}), 500
        
        data = request.get_json() or {}
        
        # Support both old 'content' field and new title/description
        title = data.get('title', data.get('content', ''))
        description = data.get('description', '')
        
        if not title:
            return jsonify({"success": False, "error": "Title or content required"}), 400
        
        requirement_id = engine.requirements.add_requirement(
            title=title,
            description=description,
            priority=data.get('priority', 'medium'),
            category=data.get('category', 'general'),
            tags=data.get('tags', [])
        )
        
        return jsonify({
            "success": True,
            "requirement_id": requirement_id,
            "message": f"Requirement added: {title[:50]}..."
        })
    except Exception as e:
        logger.error(f"Error adding requirement: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@memory_bp.route('/requirements', methods=['GET'])
def get_requirements():
    """Get stored requirements."""
    try:
        engine = get_memory_engine()
        if not engine:
            return jsonify({"success": False, "error": "Memory engine not available"}), 500
        
        status = request.args.get('status', '')
        priority = request.args.get('priority', '')
        category = request.args.get('category', '')
        
        reqs = engine.requirements.get_all_requirements()
        
        # Filter if specified
        if status:
            reqs = [r for r in reqs if r.get('status') == status]
        if priority:
            reqs = [r for r in reqs if r.get('priority', '').upper() == priority.upper()]
        if category:
            reqs = [r for r in reqs if r.get('category') == category]
        
        return jsonify({"success": True, "requirements": reqs})
    except Exception as e:
        logger.error(f"Error getting requirements: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@memory_bp.route('/requirements/update', methods=['POST'])
def update_requirement():
    """Update a requirement."""
    try:
        engine = get_memory_engine()
        if not engine:
            return jsonify({"success": False, "error": "Memory engine not available"}), 500
        
        data = request.get_json() or {}
        requirement_id = data.get('requirement_id')
        
        if not requirement_id:
            return jsonify({"success": False, "error": "requirement_id required"}), 400
        
        result = engine.requirements.update_requirement(
            requirement_id=requirement_id,
            status=data.get('status'),
            notes=data.get('notes')
        )
        
        return jsonify({"success": result})
    except Exception as e:
        logger.error(f"Error updating requirement: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# ============================================================================
# CLARIFICATION ENDPOINTS
# ============================================================================

@memory_bp.route('/clarifications', methods=['POST'])
def add_clarification():
    """Add a clarification."""
    try:
        engine = get_memory_engine()
        if not engine:
            return jsonify({"success": False, "error": "Memory engine not available"}), 500
        
        data = request.get_json() or {}
        
        # Build question: prepend topic if provided
        topic = data.get('topic', '')
        question = data.get('question', '')
        if topic and question:
            full_question = f"[{topic}] {question}"
        elif topic:
            full_question = topic
        else:
            full_question = question
        
        result = engine.clarifications.add_clarification(
            question=full_question,
            context=data.get('context', ''),
            options=data.get('options', []),
            priority=data.get('priority', 'medium'),
            default_answer=data.get('answer', None)
        )
        
        # If a default_answer was provided, auto-answer the clarification
        answer = data.get('answer', '')
        if answer and hasattr(result, 'clarification_id'):
            engine.clarifications.answer_clarification(result.clarification_id, answer)
        
        clar_id = result.clarification_id if hasattr(result, 'clarification_id') else str(result)
        
        return jsonify({"success": True, "clarification_id": clar_id})
    except Exception as e:
        logger.error(f"Error adding clarification: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@memory_bp.route('/clarifications', methods=['GET'])
def get_clarifications():
    """Get clarifications."""
    try:
        engine = get_memory_engine()
        if not engine:
            return jsonify({"success": False, "error": "Memory engine not available"}), 500
        
        topic = request.args.get('topic', '')
        
        clars = [c.to_dict() for c in engine.clarifications.clarifications.values()]
        
        if topic:
            clars = [c for c in clars if c.get('topic', '').lower() == topic.lower()]
        
        return jsonify({"success": True, "clarifications": clars})
    except Exception as e:
        logger.error(f"Error getting clarifications: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# ============================================================================
# CONTEXT ENDPOINT (CRITICAL)
# ============================================================================

@memory_bp.route('/context', methods=['GET'])
def get_context():
    """
    Get full memory context - requirements, credentials (metadata), clarifications.
    This is the most important endpoint for maintaining context across sessions.
    """
    try:
        engine = get_memory_engine()
        if not engine:
            return jsonify({"success": False, "error": "Memory engine not available"}), 500
        
        context = engine.get_full_context()
        
        return jsonify({
            "success": True,
            **context
        })
    except Exception as e:
        logger.error(f"Error getting context: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# ============================================================================
# GENERAL MEMORY ENDPOINTS
# ============================================================================

@memory_bp.route('/store', methods=['POST'])
def store_data():
    """Store arbitrary data."""
    try:
        engine = get_memory_engine()
        if not engine:
            return jsonify({"success": False, "error": "Memory engine not available"}), 500
        
        data = request.get_json() or {}
        key = data.get('key')
        value = data.get('value')
        
        if not key:
            return jsonify({"success": False, "error": "Key required"}), 400
        
        # Use general memory store
        engine.store(key, value, category=data.get('category', 'general'))
        
        return jsonify({"success": True})
    except Exception as e:
        logger.error(f"Error storing data: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@memory_bp.route('/recall', methods=['GET'])
def recall_data():
    """Recall stored data."""
    try:
        engine = get_memory_engine()
        if not engine:
            return jsonify({"success": False, "error": "Memory engine not available"}), 500
        
        key = request.args.get('key')
        
        if not key:
            return jsonify({"success": False, "error": "Key required"}), 400
        
        value = engine.recall(key)
        
        if value is not None:
            return jsonify({"success": True, "value": value})
        else:
            return jsonify({"success": False, "error": "Key not found"}), 404
    except Exception as e:
        logger.error(f"Error recalling data: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@memory_bp.route('/search', methods=['GET'])
def search_memory():
    """Search memory."""
    try:
        engine = get_memory_engine()
        if not engine:
            return jsonify({"success": False, "error": "Memory engine not available"}), 500
        
        query = request.args.get('query', '')
        category = request.args.get('category', '')
        
        results = engine.search(query, category)
        
        return jsonify({"success": True, "results": results})
    except Exception as e:
        logger.error(f"Error searching memory: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# ============================================================================
# HEALTH ENDPOINT
# ============================================================================

@memory_bp.route('/health', methods=['GET'])
def memory_health():
    """Check memory system health."""
    try:
        engine = get_memory_engine()
        
        return jsonify({
            "success": True,
            "status": "healthy" if engine else "degraded",
            "engine_available": engine is not None,
            "version": "4.6.1"
        })
    except Exception as e:
        return jsonify({
            "success": False,
            "status": "unhealthy",
            "error": str(e)
        }), 500


# ============================================================================
# EXPORTS
# ============================================================================

__all__ = ['memory_bp', 'init_memory_routes', 'get_memory_engine', 'set_memory_engine']
