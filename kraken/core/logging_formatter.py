#!/usr/bin/env python3
"""
Kraken AI - Logging Formatter v4.6.1 "VoidSpectre"

Custom logging formatter with colored output.

Author: Kraken AI Team
Version: 4.6.1
"""

import logging
from typing import Dict

# ============================================================================
# COLORS Dictionary (standalone for this module)
# ============================================================================

COLORS: Dict[str, str] = {
    # Reset
    'RESET': '\033[0m',
    
    # Standard colors
    'BLACK': '\033[30m',
    'RED': '\033[31m',
    'GREEN': '\033[32m',
    'YELLOW': '\033[33m',
    'BLUE': '\033[34m',
    'MAGENTA': '\033[35m',
    'CYAN': '\033[36m',
    'WHITE': '\033[37m',
    
    # Bright colors
    'BRIGHT_BLACK': '\033[90m',
    'BRIGHT_RED': '\033[91m',
    'BRIGHT_GREEN': '\033[92m',
    'BRIGHT_YELLOW': '\033[93m',
    'BRIGHT_BLUE': '\033[94m',
    'BRIGHT_MAGENTA': '\033[95m',
    'BRIGHT_CYAN': '\033[96m',
    'BRIGHT_WHITE': '\033[97m',
    
    # Styles
    'BOLD': '\033[1m',
    'DIM': '\033[2m',
    'UNDERLINE': '\033[4m',
    
    # Log levels
    'DEBUG': '\033[36m',      # Cyan
    'INFO': '\033[32m',       # Green
    'WARNING': '\033[33m',    # Yellow
    'ERROR': '\033[31m',      # Red
    'CRITICAL': '\033[1;31m', # Bold Red
}


class ColoredFormatter(logging.Formatter):
    """
    Custom logging formatter that adds colors to log output.
    """
    
    # Level to color mapping
    LEVEL_COLORS = {
        logging.DEBUG: COLORS['CYAN'],
        logging.INFO: COLORS['GREEN'],
        logging.WARNING: COLORS['YELLOW'],
        logging.ERROR: COLORS['RED'],
        logging.CRITICAL: COLORS['BRIGHT_RED'],
    }
    
    def __init__(self, fmt: str = None, datefmt: str = None, use_colors: bool = True):
        """
        Initialize the colored formatter.
        
        Args:
            fmt: Log message format string
            datefmt: Date format string
            use_colors: Whether to use colors (disable for file logging)
        """
        super().__init__(fmt, datefmt)
        self.use_colors = use_colors
        
        # Default format if not provided
        if fmt is None:
            self._fmt = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        else:
            self._fmt = fmt
    
    # Short level name mapping
    LEVEL_SHORT = {
        logging.DEBUG: 'DBG',
        logging.INFO: 'INF',
        logging.WARNING: 'WRN',
        logging.ERROR: 'ERR',
        logging.CRITICAL: 'CRT',
    }

    # Name shortening map (applied to both console and file output)
    NAME_SHORTEN = {
        'aware_command_executor': 'aw_exec',
        'command_executor': 'cmd_exec',
        'persistent_memory': 'memory',
        'intelligence_enhanced': 'intel+',
        'process_workflows': 'proc_wf',
        'awareness_engine': 'aw_engine',
    }

    # Prefix shortening (applied after component extraction)
    PREFIX_SHORTEN = {
        'server_': 's_',
        'tools_': 't_',
        'awareness_': 'aw_',
    }

    @classmethod
    def _shorten_name(cls, name: str) -> str:
        """Shorten a logger name for display."""
        short = name.rsplit('.', 1)[-1] if '.' in name else name
        # Full replacements first
        for long, short_val in cls.NAME_SHORTEN.items():
            short = short.replace(long, short_val)
        # Prefix replacements
        for prefix, repl in cls.PREFIX_SHORTEN.items():
            short = short.replace(prefix, repl)
        if short == '__main__':
            short = 'main'
        return short

    def format(self, record: logging.LogRecord) -> str:
        """Format log record with colors, short levels, and truncated names."""
        # Store originals
        orig_levelname = record.levelname
        orig_name = record.name
        orig_msg = record.msg

        # Always shorten name (both console and file)
        short_name = self._shorten_name(record.name)

        if not self.use_colors:
            record.name = short_name
            result = super().format(record)
            record.levelname = orig_levelname
            record.name = orig_name
            record.msg = orig_msg
            return result

        color = self.LEVEL_COLORS.get(record.levelno, COLORS['WHITE'])
        reset = COLORS['RESET']
        dim = COLORS.get('DIM', '')

        # Short level: INF, WRN, ERR, etc.
        record.levelname = f"{color}{self.LEVEL_SHORT.get(record.levelno, record.levelname[:3])}{reset}"

        record.name = f"{dim}{short_name}{reset}"

        # Color the message for warnings and above
        if record.levelno >= logging.WARNING:
            record.msg = f"{color}{record.msg}{reset}"

        result = super().format(record)

        # Restore
        record.levelname = orig_levelname
        record.name = orig_name
        record.msg = orig_msg

        return result


class CompactFormatter(logging.Formatter):
    """
    Compact single-line formatter for dense logging.
    """
    
    def __init__(self, use_colors: bool = True):
        super().__init__()
        self.use_colors = use_colors
    
    def format(self, record: logging.LogRecord) -> str:
        # Short level names
        level_short = {
            logging.DEBUG: 'DBG',
            logging.INFO: 'INF',
            logging.WARNING: 'WRN',
            logging.ERROR: 'ERR',
            logging.CRITICAL: 'CRT',
        }
        
        level = level_short.get(record.levelno, '???')
        
        if self.use_colors:
            color = ColoredFormatter.LEVEL_COLORS.get(record.levelno, COLORS['WHITE'])
            reset = COLORS['RESET']
            return f"{color}[{level}]{reset} {record.getMessage()}"
        else:
            return f"[{level}] {record.getMessage()}"


def setup_colored_logging(
    level: int = logging.INFO,
    fmt: str = None,
    datefmt: str = None
) -> logging.Logger:
    """
    Set up colored logging for the root logger.
    
    Args:
        level: Logging level
        fmt: Format string
        datefmt: Date format string
        
    Returns:
        Configured root logger
    """
    logger = logging.getLogger()
    logger.setLevel(level)
    
    # Remove existing handlers
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
    
    # Add colored console handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(ColoredFormatter(fmt, datefmt, use_colors=True))
    logger.addHandler(console_handler)
    
    return logger


# ============================================================================
# Exports
# ============================================================================

__all__ = [
    'COLORS',
    'ColoredFormatter',
    'CompactFormatter',
    'setup_colored_logging',
]
