#!/usr/bin/env python3
"""
Kraken AI - Cache System v4.6.1 "VoidSpectre"

Provides caching with automatic Redis connection (passwordless) or in-memory fallback.
Redis is optional - the system works perfectly with in-memory cache.

Features:
- Auto-detect Redis availability (tries passwordless first, then with password)
- Automatic silent fallback to in-memory cache
- No configuration required - works out of the box
- Thread-safe operations
- No warning spam when Redis unavailable

Author: Kraken AI Team
Version: 4.6.1
"""

import os
import json
import time
import logging
import threading
from typing import Any, Optional, Dict
from datetime import datetime, timedelta
import hashlib

logger = logging.getLogger(__name__)

# ============================================================================
# REDIS CONNECTION (Smart auto-detection)
# ============================================================================

_redis_client = None
_redis_available = False
_redis_checked = False
_redis_lock = threading.Lock()


def _try_redis_connection():
    """
    Try to connect to Redis intelligently:
    1. First try passwordless (common local setup)
    2. Then try with password from environment
    3. Fallback to memory cache silently
    """
    global _redis_client, _redis_available, _redis_checked
    
    with _redis_lock:
        if _redis_checked:
            return _redis_available
        
        _redis_checked = True
        
        try:
            import redis
        except ImportError:
            logger.debug("Redis package not installed - using memory cache")
            _redis_available = False
            return False
        
        host = os.environ.get('REDIS_HOST', 'localhost')
        port = int(os.environ.get('REDIS_PORT', 6379))
        db = int(os.environ.get('REDIS_DB', 0))
        
        # Try 1: Passwordless connection (most common local setup)
        try:
            client = redis.Redis(
                host=host,
                port=port,
                db=db,
                decode_responses=True,
                socket_timeout=2,
                socket_connect_timeout=2
            )
            client.ping()
            _redis_client = client
            _redis_available = True
            logger.info("✅ Redis connected (no password)")
            return True
        except redis.exceptions.AuthenticationError:
            # Redis requires password - try with password from env
            password = os.environ.get('REDIS_PASSWORD', '')
            if password:
                try:
                    client = redis.Redis(
                        host=host,
                        port=port,
                        db=db,
                        password=password,
                        decode_responses=True,
                        socket_timeout=2
                    )
                    client.ping()
                    _redis_client = client
                    _redis_available = True
                    logger.info("✅ Redis connected (with password)")
                    return True
                except Exception as e:
                    logger.debug(f"Redis auth failed: {e}")
            else:
                # No warning - just silently use memory cache
                logger.debug("Redis requires password, REDIS_PASSWORD not set - using memory cache")
        except redis.exceptions.ConnectionError:
            logger.debug("Redis not running - using memory cache")
        except Exception as e:
            logger.debug(f"Redis connection failed: {e}")
        
        _redis_available = False
        return False


def get_redis_client():
    """Get Redis client if available"""
    _try_redis_connection()
    return _redis_client if _redis_available else None


def is_redis_available() -> bool:
    """Check if Redis is available"""
    _try_redis_connection()
    return _redis_available


# ============================================================================
# IN-MEMORY CACHE
# ============================================================================

class InMemoryCache:
    """Thread-safe in-memory cache with TTL support"""
    
    def __init__(self):
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.RLock()
    
    def set(self, key: str, value: Any, ttl: int = 300) -> bool:
        """Set a value with optional TTL (seconds)"""
        with self._lock:
            self._cache[key] = {
                'value': value,
                'expires_at': time.time() + ttl if ttl else None,
                'created_at': time.time()
            }
        return True
    
    def get(self, key: str) -> Optional[Any]:
        """Get a value, returns None if expired or not found"""
        with self._lock:
            if key not in self._cache:
                return None
            
            entry = self._cache[key]
            if entry['expires_at'] and time.time() > entry['expires_at']:
                del self._cache[key]
                return None
            
            return entry['value']
    
    def delete(self, key: str) -> bool:
        """Delete a key"""
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False
    
    def exists(self, key: str) -> bool:
        """Check if key exists and is not expired"""
        return self.get(key) is not None
    
    def clear(self):
        """Clear all cache entries"""
        with self._lock:
            self._cache.clear()
    
    def size(self) -> int:
        """Get number of items in cache"""
        with self._lock:
            # Clean expired entries first
            now = time.time()
            self._cache = {
                k: v for k, v in self._cache.items()
                if not v['expires_at'] or v['expires_at'] > now
            }
            return len(self._cache)
    
    def keys(self, pattern: str = "*") -> list:
        """Get keys matching pattern (simple * wildcard support)"""
        with self._lock:
            if pattern == "*":
                return list(self._cache.keys())
            
            # Simple pattern matching
            prefix = pattern.rstrip('*')
            return [k for k in self._cache.keys() if k.startswith(prefix)]


# Global in-memory cache instance
_memory_cache = InMemoryCache()


# ============================================================================
# UNIFIED CACHE MANAGER
# ============================================================================

class CacheManager:
    """
    Unified cache manager that automatically uses Redis if available,
    otherwise falls back to in-memory cache.
    
    Usage:
        cache = CacheManager()
        cache.set("key", "value", ttl=300)
        value = cache.get("key")
    """
    
    def __init__(self, namespace: str = "kraken", default_ttl: int = 300):
        self.namespace = namespace
        self.default_ttl = default_ttl
        self._using_redis = _try_redis_connection()
        
        # Log only once on first creation
        if not self._using_redis:
            logger.debug(f"CacheManager '{namespace}' using memory cache")
    
    def _make_key(self, key: str) -> str:
        """Create namespaced key"""
        return f"{self.namespace}:{key}"
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set a value in cache"""
        full_key = self._make_key(key)
        ttl = ttl if ttl is not None else self.default_ttl
        
        if self._using_redis and _redis_client:
            try:
                serialized = json.dumps(value) if not isinstance(value, str) else value
                _redis_client.setex(full_key, ttl, serialized)
                return True
            except Exception as e:
                logger.debug(f"Redis set failed: {e}")
                # Fallback to memory
        
        return _memory_cache.set(full_key, value, ttl)
    
    def get(self, key: str) -> Optional[Any]:
        """Get a value from cache"""
        full_key = self._make_key(key)
        
        if self._using_redis and _redis_client:
            try:
                value = _redis_client.get(full_key)
                if value:
                    try:
                        return json.loads(value)
                    except json.JSONDecodeError:
                        return value
                return None
            except Exception as e:
                logger.debug(f"Redis get failed: {e}")
        
        return _memory_cache.get(full_key)
    
    def delete(self, key: str) -> bool:
        """Delete a key from cache"""
        full_key = self._make_key(key)
        
        if self._using_redis and _redis_client:
            try:
                _redis_client.delete(full_key)
                return True
            except Exception as e:
                logger.debug(f"Redis delete failed: {e}")
        
        return _memory_cache.delete(full_key)
    
    def exists(self, key: str) -> bool:
        """Check if key exists"""
        full_key = self._make_key(key)
        
        if self._using_redis and _redis_client:
            try:
                return bool(_redis_client.exists(full_key))
            except Exception:
                pass
        
        return _memory_cache.exists(full_key)
    
    def clear_namespace(self):
        """Clear all keys in this namespace"""
        pattern = f"{self.namespace}:*"
        
        if self._using_redis and _redis_client:
            try:
                keys = _redis_client.keys(pattern)
                if keys:
                    _redis_client.delete(*keys)
                return
            except Exception:
                pass
        
        # For memory cache, delete matching keys
        for key in _memory_cache.keys(pattern):
            _memory_cache.delete(key)
    
    def status(self) -> Dict[str, Any]:
        """Get cache status"""
        return {
            'backend': 'redis' if self._using_redis else 'memory',
            'redis_available': self._using_redis,
            'namespace': self.namespace,
            'default_ttl': self.default_ttl,
            'memory_cache_size': _memory_cache.size()
        }


# ============================================================================
# SCAN RESULT CACHE (Higher-level caching for tool results)
# ============================================================================

class KrakenCache:
    """
    High-level cache for scan results with hash-based keys.
    Automatically handles serialization and TTL management.
    """
    
    def __init__(self, namespace: str = "scans", ttl: int = 3600):
        self.cache = CacheManager(namespace=namespace, default_ttl=ttl)
        self.ttl = ttl
    
    def _hash_key(self, tool: str, target: str, params: dict) -> str:
        """Create a hash key from tool, target, and params"""
        key_data = f"{tool}:{target}:{json.dumps(params, sort_keys=True)}"
        return hashlib.md5(key_data.encode()).hexdigest()
    
    def get_cached_result(self, tool: str, target: str, params: dict = None) -> Optional[Dict]:
        """Get cached result for a scan"""
        key = self._hash_key(tool, target, params or {})
        result = self.cache.get(key)
        
        if result:
            logger.debug(f"Cache HIT: {tool} on {target}")
            return result
        
        logger.debug(f"Cache MISS: {tool} on {target}")
        return None
    
    def cache_result(self, tool: str, target: str, result: Dict, params: dict = None, ttl: int = None):
        """Cache a scan result"""
        key = self._hash_key(tool, target, params or {})
        result['_cached_at'] = datetime.now().isoformat()
        self.cache.set(key, result, ttl or self.ttl)
        logger.debug(f"Cached: {tool} on {target}")
    
    def invalidate(self, tool: str, target: str, params: dict = None):
        """Invalidate a cached result"""
        key = self._hash_key(tool, target, params or {})
        self.cache.delete(key)
    
    def status(self) -> Dict[str, Any]:
        """Get cache status"""
        return self.cache.status()


# ============================================================================
# EXPORTS
# ============================================================================

__all__ = [
    'CacheManager',
    'KrakenCache', 
    'InMemoryCache',
    'get_redis_client',
    'is_redis_available',
]


# Module-level cache instance for convenience
_default_cache = None

def get_cache() -> CacheManager:
    """Get the default cache manager instance"""
    global _default_cache
    if _default_cache is None:
        _default_cache = CacheManager()
    return _default_cache


# ============================================================================
# CACHED DECORATOR
# ============================================================================

def cached(ttl: int = 300, key_prefix: str = ""):
    """
    Decorator to cache function results.
    
    Usage:
        @cached(ttl=300, key_prefix="myfunction")
        def my_expensive_function(arg1, arg2):
            return compute_something(arg1, arg2)
    
    Args:
        ttl: Time to live in seconds (default 300)
        key_prefix: Prefix for cache key (default: function name)
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            # Generate cache key
            prefix = key_prefix or func.__name__
            key_parts = [prefix]
            key_parts.extend(str(a) for a in args)
            key_parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()))
            cache_key = ":".join(key_parts)
            
            # Try to get from cache
            cache = get_cache()
            result = cache.get(cache_key)
            
            if result is not None:
                return result
            
            # Call function and cache result
            result = func(*args, **kwargs)
            cache.set(cache_key, result, ttl)
            return result
        
        wrapper.__name__ = func.__name__
        wrapper.__doc__ = func.__doc__
        return wrapper
    
    return decorator


# Add to exports
__all__.append('cached')
__all__.append('get_cache')
