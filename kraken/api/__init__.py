"""
Kraken API Module - v4.6.1
Flask blueprints and API endpoints
"""

from api.middleware import (
    MiddlewareManager,
    FlaskCompressionMiddleware,
    FlaskRateLimitMiddleware,
    FlaskPerformanceMiddleware,
    FlaskCORSMiddleware,
    FlaskSecurityHeadersMiddleware,
    FlaskRequestIDMiddleware
)

# Import awareness routes for easy access
try:
    from api.awareness_routes import register_awareness_routes
    AWARENESS_AVAILABLE = True
except ImportError:
    AWARENESS_AVAILABLE = False
    register_awareness_routes = None

# Import memory routes for easy access
try:
    from api.memory_routes import memory_bp, init_memory_routes
    MEMORY_AVAILABLE = True
except ImportError:
    MEMORY_AVAILABLE = False
    memory_bp = None
    init_memory_routes = None

__all__ = [
    'MiddlewareManager',
    'FlaskCompressionMiddleware',
    'FlaskRateLimitMiddleware',
    'FlaskPerformanceMiddleware',
    'FlaskCORSMiddleware',
    'FlaskSecurityHeadersMiddleware',
    'FlaskRequestIDMiddleware',
    'register_awareness_routes',
    'AWARENESS_AVAILABLE',
    'memory_bp',
    'init_memory_routes',
    'MEMORY_AVAILABLE'
]
