#!/usr/bin/env python3
"""
Kraken AI - Core Package v4.6.1 "VoidSpectre"

Core modules for the Kraken AI penetration testing framework.

Author: Kraken AI Team
Version: 4.6.1
"""

# Visual formatting
from core.visual import (
    ModernVisualEngine,
    COLORS,
    Colors,
    VERSION,
    CODENAME,
    banner,
    short_banner,
    format_status,
    format_progress,
    format_table,
    success,
    error,
    warning,
    info,
)

# Cache system
from core.cache import (
    CacheManager,
    KrakenCache,
    InMemoryCache,
    cached,
    get_cache,
)

# Logging
from core.logging_formatter import ColoredFormatter

# Telemetry
from core.telemetry import TelemetryCollector

# Agent prompts
from core.agent_prompts import (
    DEV_SYSTEM_PROMPT,
    PENTESTER_SYSTEM_PROMPT,
    MEMORY_CONTEXT_BLOCK,
)

# Version info
__version__ = "4.6.1"
__codename__ = "VoidSpectre"

__all__ = [
    # Visual
    'ModernVisualEngine', 'COLORS', 'Colors', 'VERSION', 'CODENAME',
    'banner', 'short_banner', 'format_status', 'format_progress',
    'format_table', 'success', 'error', 'warning', 'info',
    # Cache
    'CacheManager', 'KrakenCache', 'InMemoryCache', 'cached', 'get_cache',
    # Logging
    'ColoredFormatter',
    # Telemetry
    'TelemetryCollector',
    # Prompts
    'DEV_SYSTEM_PROMPT', 'PENTESTER_SYSTEM_PROMPT', 'MEMORY_CONTEXT_BLOCK',
    # Version
    '__version__', '__codename__',
]
