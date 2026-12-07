#!/usr/bin/env python3
"""
Kraken AI Task Logging System - v7.0

Comprehensive logging system that persists task history, execution logs,
and provides rich querying capabilities for long-running operations.

Features:
- Structured task logging with automatic categorization
- Log rotation and archival
- Real-time log streaming
- Query interface for historical analysis
- Export to multiple formats (JSON, HTML, Markdown)
- Integration with context persistence system

Author: Kraken AI Team
Version: 7.0.0
"""

import os
import json
import time
import gzip
import logging
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable, Generator
from dataclasses import dataclass, field, asdict
from collections import deque
from enum import Enum
import uuid
import re

logger = logging.getLogger(__name__)


# ============================================================================
# ENUMS AND CONFIGURATION
# ============================================================================

class LogLevel(Enum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"
    SUCCESS = "success"


class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class LogCategory(Enum):
    SCAN = "scan"
    EXPLOIT = "exploit"
    RECON = "recon"
    ANALYSIS = "analysis"
    SYSTEM = "system"
    ERROR = "error"
    USER = "user"


@dataclass
class LogConfig:
    """Configuration for task logging system"""
    base_dir: str = "./logs"
    max_log_file_size_mb: float = 50.0
    max_log_files: int = 100
    retention_days: int = 30
    enable_compression: bool = True
    enable_real_time_streaming: bool = True
    buffer_size: int = 1000


DEFAULT_LOG_CONFIG = LogConfig()


# ============================================================================
# DATA CLASSES
# ============================================================================

@dataclass
class LogEntry:
    """Single log entry"""
    entry_id: str
    timestamp: str
    level: str
    category: str
    task_id: Optional[str]
    tool: Optional[str]
    target: Optional[str]
    message: str
    details: Dict[str, Any] = field(default_factory=dict)
    execution_time: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'LogEntry':
        return cls(**data)
    
    def to_formatted_string(self, include_details: bool = False) -> str:
        """Format log entry as readable string"""
        level_emoji = {
            "debug": "🔍",
            "info": "ℹ️",
            "warning": "⚠️",
            "error": "❌",
            "critical": "🔥",
            "success": "✅"
        }
        
        emoji = level_emoji.get(self.level.lower(), "📝")
        parts = [f"[{self.timestamp}]", emoji, f"[{self.level.upper()}]"]
        
        if self.task_id:
            parts.append(f"[Task: {self.task_id}]")
        if self.tool:
            parts.append(f"[{self.tool}]")
        if self.target:
            parts.append(f"→ {self.target}")
        
        parts.append(self.message)
        
        if self.execution_time:
            parts.append(f"({self.execution_time:.2f}s)")
        
        result = " ".join(parts)
        
        if include_details and self.details:
            result += f"\n    Details: {json.dumps(self.details, indent=2)}"
        
        return result


@dataclass
class TaskLog:
    """Complete log for a task"""
    task_id: str
    task_name: str
    created_at: str
    status: str
    target: Optional[str] = None
    tool: Optional[str] = None
    entries: List[LogEntry] = field(default_factory=list)
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    total_duration: Optional[float] = None
    result_summary: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["entries"] = [e.to_dict() if isinstance(e, LogEntry) else e for e in self.entries]
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TaskLog':
        entries = [LogEntry.from_dict(e) if isinstance(e, dict) else e for e in data.get("entries", [])]
        data["entries"] = entries
        return cls(**data)


# ============================================================================
# LOG STREAM HANDLERS
# ============================================================================

class LogStreamHandler:
    """Base class for log stream handlers"""
    
    def handle(self, entry: LogEntry):
        raise NotImplementedError


class ConsoleStreamHandler(LogStreamHandler):
    """Stream logs to console"""
    
    def __init__(self, min_level: LogLevel = LogLevel.INFO):
        self.min_level = min_level
        self._level_order = ["debug", "info", "warning", "error", "critical", "success"]
    
    def handle(self, entry: LogEntry):
        entry_level_idx = self._level_order.index(entry.level.lower()) if entry.level.lower() in self._level_order else 1
        min_level_idx = self._level_order.index(self.min_level.value)
        
        if entry_level_idx >= min_level_idx:
            print(entry.to_formatted_string())


class CallbackStreamHandler(LogStreamHandler):
    """Stream logs to callback function"""
    
    def __init__(self, callback: Callable[[LogEntry], None]):
        self.callback = callback
    
    def handle(self, entry: LogEntry):
        try:
            self.callback(entry)
        except Exception as e:
            logger.error(f"Log callback error: {e}")


# ============================================================================
# TASK LOGGER
# ============================================================================

class TaskLogger:
    """Main task logging system"""
    
    def __init__(self, config: LogConfig = DEFAULT_LOG_CONFIG):
        self.config = config
        self.base_dir = Path(config.base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        
        # Create subdirectories
        (self.base_dir / "tasks").mkdir(exist_ok=True)
        (self.base_dir / "daily").mkdir(exist_ok=True)
        (self.base_dir / "archive").mkdir(exist_ok=True)
        
        # In-memory buffer for recent logs
        self._buffer: deque = deque(maxlen=config.buffer_size)
        self._active_tasks: Dict[str, TaskLog] = {}
        self._stream_handlers: List[LogStreamHandler] = []
        self._lock = threading.Lock()
        
        # Current daily log file
        self._current_date = datetime.now().strftime("%Y-%m-%d")
        self._daily_log_file = self.base_dir / "daily" / f"{self._current_date}.jsonl"
        
        logger.info(f"📝 TaskLogger initialized at {self.base_dir}")
    
    def add_stream_handler(self, handler: LogStreamHandler):
        """Add a stream handler for real-time log streaming"""
        self._stream_handlers.append(handler)
    
    def remove_stream_handler(self, handler: LogStreamHandler):
        """Remove a stream handler"""
        if handler in self._stream_handlers:
            self._stream_handlers.remove(handler)
    
    def _rotate_daily_log(self):
        """Check and rotate daily log file if date changed"""
        current_date = datetime.now().strftime("%Y-%m-%d")
        if current_date != self._current_date:
            # Compress old log file
            if self.config.enable_compression and self._daily_log_file.exists():
                with open(self._daily_log_file, 'rb') as f_in:
                    with gzip.open(f"{self._daily_log_file}.gz", 'wb') as f_out:
                        f_out.write(f_in.read())
                self._daily_log_file.unlink()
            
            self._current_date = current_date
            self._daily_log_file = self.base_dir / "daily" / f"{current_date}.jsonl"
    
    def _write_to_daily_log(self, entry: LogEntry):
        """Write entry to daily log file"""
        self._rotate_daily_log()
        
        with open(self._daily_log_file, 'a') as f:
            f.write(json.dumps(entry.to_dict()) + "\n")
    
    def _stream_entry(self, entry: LogEntry):
        """Stream entry to all handlers"""
        if self.config.enable_real_time_streaming:
            for handler in self._stream_handlers:
                try:
                    handler.handle(entry)
                except Exception as e:
                    logger.error(f"Stream handler error: {e}")
    
    def log(
        self,
        level: LogLevel,
        message: str,
        category: LogCategory = LogCategory.SYSTEM,
        task_id: Optional[str] = None,
        tool: Optional[str] = None,
        target: Optional[str] = None,
        details: Dict[str, Any] = None,
        execution_time: Optional[float] = None
    ) -> LogEntry:
        """Log an entry"""
        entry = LogEntry(
            entry_id=f"log_{uuid.uuid4().hex[:12]}",
            timestamp=datetime.now().isoformat(),
            level=level.value,
            category=category.value,
            task_id=task_id,
            tool=tool,
            target=target,
            message=message,
            details=details or {},
            execution_time=execution_time
        )
        
        with self._lock:
            # Add to buffer
            self._buffer.append(entry)
            
            # Add to active task if exists
            if task_id and task_id in self._active_tasks:
                self._active_tasks[task_id].entries.append(entry)
            
            # Write to daily log
            self._write_to_daily_log(entry)
        
        # Stream to handlers
        self._stream_entry(entry)
        
        return entry
    
    # Convenience methods
    def debug(self, message: str, **kwargs) -> LogEntry:
        return self.log(LogLevel.DEBUG, message, **kwargs)
    
    def info(self, message: str, **kwargs) -> LogEntry:
        return self.log(LogLevel.INFO, message, **kwargs)
    
    def warning(self, message: str, **kwargs) -> LogEntry:
        return self.log(LogLevel.WARNING, message, **kwargs)
    
    def error(self, message: str, **kwargs) -> LogEntry:
        return self.log(LogLevel.ERROR, message, **kwargs)
    
    def critical(self, message: str, **kwargs) -> LogEntry:
        return self.log(LogLevel.CRITICAL, message, **kwargs)
    
    def success(self, message: str, **kwargs) -> LogEntry:
        return self.log(LogLevel.SUCCESS, message, **kwargs)
    
    def start_task(
        self,
        task_name: str,
        target: Optional[str] = None,
        tool: Optional[str] = None,
        metadata: Dict[str, Any] = None
    ) -> TaskLog:
        """Start logging for a new task"""
        task_id = f"task_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        
        task_log = TaskLog(
            task_id=task_id,
            task_name=task_name,
            created_at=datetime.now().isoformat(),
            status=TaskStatus.RUNNING.value,
            target=target,
            tool=tool,
            start_time=datetime.now().isoformat(),
            metadata=metadata or {}
        )
        
        with self._lock:
            self._active_tasks[task_id] = task_log
        
        self.log(
            LogLevel.INFO,
            f"Task started: {task_name}",
            category=LogCategory.SYSTEM,
            task_id=task_id,
            tool=tool,
            target=target
        )
        
        return task_log
    
    def end_task(
        self,
        task_id: str,
        status: TaskStatus = TaskStatus.COMPLETED,
        result_summary: Optional[str] = None
    ) -> Optional[TaskLog]:
        """End a task and save its log"""
        with self._lock:
            if task_id not in self._active_tasks:
                return None
            
            task_log = self._active_tasks[task_id]
            task_log.status = status.value
            task_log.end_time = datetime.now().isoformat()
            task_log.result_summary = result_summary
            
            # Calculate duration
            if task_log.start_time:
                start = datetime.fromisoformat(task_log.start_time)
                end = datetime.fromisoformat(task_log.end_time)
                task_log.total_duration = (end - start).total_seconds()
            
            # Save task log
            self._save_task_log(task_log)
            
            # Remove from active tasks
            del self._active_tasks[task_id]
        
        self.log(
            LogLevel.SUCCESS if status == TaskStatus.COMPLETED else LogLevel.WARNING,
            f"Task ended: {task_log.task_name} - {status.value}",
            category=LogCategory.SYSTEM,
            task_id=task_id,
            execution_time=task_log.total_duration
        )
        
        return task_log
    
    def _save_task_log(self, task_log: TaskLog):
        """Save task log to file"""
        task_file = self.base_dir / "tasks" / f"{task_log.task_id}.json"
        with open(task_file, 'w') as f:
            json.dump(task_log.to_dict(), f, indent=2)
    
    def get_task_log(self, task_id: str) -> Optional[TaskLog]:
        """Get a task log by ID"""
        # Check active tasks first
        if task_id in self._active_tasks:
            return self._active_tasks[task_id]
        
        # Check saved task logs
        task_file = self.base_dir / "tasks" / f"{task_id}.json"
        if task_file.exists():
            with open(task_file, 'r') as f:
                return TaskLog.from_dict(json.load(f))
        
        return None
    
    def get_recent_entries(self, count: int = 100) -> List[LogEntry]:
        """Get recent log entries from buffer"""
        with self._lock:
            return list(self._buffer)[-count:]
    
    def query_logs(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        level: Optional[LogLevel] = None,
        category: Optional[LogCategory] = None,
        task_id: Optional[str] = None,
        tool: Optional[str] = None,
        target: Optional[str] = None,
        message_contains: Optional[str] = None,
        limit: int = 1000
    ) -> Generator[LogEntry, None, None]:
        """Query log entries with filters"""
        # Determine which daily log files to search
        if start_date:
            start = datetime.strptime(start_date, "%Y-%m-%d")
        else:
            start = datetime.now() - timedelta(days=7)
        
        if end_date:
            end = datetime.strptime(end_date, "%Y-%m-%d")
        else:
            end = datetime.now()
        
        count = 0
        current = start
        
        while current <= end and count < limit:
            date_str = current.strftime("%Y-%m-%d")
            log_file = self.base_dir / "daily" / f"{date_str}.jsonl"
            
            # Check for compressed version
            if not log_file.exists():
                log_file_gz = Path(f"{log_file}.gz")
                if log_file_gz.exists():
                    with gzip.open(log_file_gz, 'rt') as f:
                        for line in f:
                            if count >= limit:
                                break
                            entry = LogEntry.from_dict(json.loads(line))
                            if self._matches_filters(entry, level, category, task_id, tool, target, message_contains):
                                yield entry
                                count += 1
            else:
                with open(log_file, 'r') as f:
                    for line in f:
                        if count >= limit:
                            break
                        entry = LogEntry.from_dict(json.loads(line))
                        if self._matches_filters(entry, level, category, task_id, tool, target, message_contains):
                            yield entry
                            count += 1
            
            current += timedelta(days=1)
    
    def _matches_filters(
        self,
        entry: LogEntry,
        level: Optional[LogLevel],
        category: Optional[LogCategory],
        task_id: Optional[str],
        tool: Optional[str],
        target: Optional[str],
        message_contains: Optional[str]
    ) -> bool:
        """Check if entry matches all filters"""
        if level and entry.level != level.value:
            return False
        if category and entry.category != category.value:
            return False
        if task_id and entry.task_id != task_id:
            return False
        if tool and entry.tool != tool:
            return False
        if target and entry.target != target:
            return False
        if message_contains and message_contains.lower() not in entry.message.lower():
            return False
        return True
    
    def export_to_json(self, entries: List[LogEntry], output_file: str):
        """Export log entries to JSON file"""
        with open(output_file, 'w') as f:
            json.dump([e.to_dict() for e in entries], f, indent=2)
    
    def export_to_markdown(self, entries: List[LogEntry], output_file: str, title: str = "Task Log"):
        """Export log entries to Markdown file"""
        with open(output_file, 'w') as f:
            f.write(f"# {title}\n\n")
            f.write(f"Generated: {datetime.now().isoformat()}\n\n")
            f.write("---\n\n")
            
            for entry in entries:
                level_badge = f"**[{entry.level.upper()}]**"
                f.write(f"### {entry.timestamp}\n\n")
                f.write(f"{level_badge} ")
                if entry.tool:
                    f.write(f"`{entry.tool}` ")
                if entry.target:
                    f.write(f"→ `{entry.target}` ")
                f.write(f"\n\n{entry.message}\n\n")
                if entry.details:
                    f.write("```json\n")
                    f.write(json.dumps(entry.details, indent=2))
                    f.write("\n```\n\n")
                f.write("---\n\n")
    
    def export_to_html(self, entries: List[LogEntry], output_file: str, title: str = "Task Log"):
        """Export log entries to HTML file"""
        level_colors = {
            "debug": "#6c757d",
            "info": "#0dcaf0",
            "warning": "#ffc107",
            "error": "#dc3545",
            "critical": "#6f42c1",
            "success": "#198754"
        }
        
        html = f"""<!DOCTYPE html>
<html>
<head>
    <title>{title}</title>
    <style>
        body {{ font-family: 'Segoe UI', Tahoma, sans-serif; margin: 20px; background: #1a1a2e; color: #eee; }}
        .log-entry {{ margin: 10px 0; padding: 15px; border-radius: 8px; background: #16213e; }}
        .timestamp {{ color: #888; font-size: 0.9em; }}
        .level {{ padding: 3px 8px; border-radius: 4px; font-weight: bold; font-size: 0.8em; }}
        .tool {{ color: #0dcaf0; font-family: monospace; }}
        .target {{ color: #ffc107; font-family: monospace; }}
        .message {{ margin-top: 10px; }}
        .details {{ background: #0f3460; padding: 10px; border-radius: 4px; margin-top: 10px; font-family: monospace; font-size: 0.9em; overflow-x: auto; }}
        h1 {{ color: #e94560; }}
    </style>
</head>
<body>
    <h1>🔥 {title}</h1>
    <p>Generated: {datetime.now().isoformat()}</p>
    <hr>
"""
        
        for entry in entries:
            color = level_colors.get(entry.level.lower(), "#888")
            html += f"""
    <div class="log-entry">
        <span class="timestamp">{entry.timestamp}</span>
        <span class="level" style="background: {color}; color: white;">{entry.level.upper()}</span>
        {f'<span class="tool">[{entry.tool}]</span>' if entry.tool else ''}
        {f'<span class="target">→ {entry.target}</span>' if entry.target else ''}
        <div class="message">{entry.message}</div>
        {f'<div class="details"><pre>{json.dumps(entry.details, indent=2)}</pre></div>' if entry.details else ''}
    </div>
"""
        
        html += """
</body>
</html>
"""
        
        with open(output_file, 'w') as f:
            f.write(html)
    
    def cleanup_old_logs(self):
        """Clean up logs older than retention period"""
        cutoff_date = datetime.now() - timedelta(days=self.config.retention_days)
        
        # Clean daily logs
        for log_file in (self.base_dir / "daily").glob("*"):
            try:
                file_date_str = log_file.stem.replace(".jsonl", "").replace(".json", "")
                file_date = datetime.strptime(file_date_str, "%Y-%m-%d")
                if file_date < cutoff_date:
                    log_file.unlink()
                    logger.info(f"🗑️ Deleted old log: {log_file.name}")
            except ValueError:
                continue
        
        # Clean old task logs
        for task_file in (self.base_dir / "tasks").glob("*.json"):
            try:
                with open(task_file, 'r') as f:
                    data = json.load(f)
                    created_at = datetime.fromisoformat(data.get("created_at", ""))
                    if created_at < cutoff_date:
                        task_file.unlink()
                        logger.info(f"🗑️ Deleted old task log: {task_file.name}")
            except Exception:
                continue
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get logging statistics"""
        stats = {
            "active_tasks": len(self._active_tasks),
            "buffer_size": len(self._buffer),
            "log_directory": str(self.base_dir)
        }
        
        # Count log files
        daily_logs = list((self.base_dir / "daily").glob("*"))
        task_logs = list((self.base_dir / "tasks").glob("*.json"))
        
        stats["daily_log_files"] = len(daily_logs)
        stats["task_log_files"] = len(task_logs)
        
        # Calculate total size
        total_size = sum(f.stat().st_size for f in daily_logs if f.exists())
        total_size += sum(f.stat().st_size for f in task_logs if f.exists())
        stats["total_size_mb"] = total_size / (1024 * 1024)
        
        return stats


# ============================================================================
# GLOBAL LOGGER INSTANCE
# ============================================================================

_global_task_logger: Optional[TaskLogger] = None


def get_task_logger(config: LogConfig = None) -> TaskLogger:
    """Get or create global task logger"""
    global _global_task_logger
    if _global_task_logger is None:
        _global_task_logger = TaskLogger(config or DEFAULT_LOG_CONFIG)
    return _global_task_logger


def init_task_logger(config: LogConfig = None) -> TaskLogger:
    """Initialize global task logger with custom config"""
    global _global_task_logger
    _global_task_logger = TaskLogger(config or DEFAULT_LOG_CONFIG)
    return _global_task_logger


# ============================================================================
# CONVENIENCE FUNCTIONS
# ============================================================================

def log_info(message: str, **kwargs) -> LogEntry:
    return get_task_logger().info(message, **kwargs)


def log_error(message: str, **kwargs) -> LogEntry:
    return get_task_logger().error(message, **kwargs)


def log_success(message: str, **kwargs) -> LogEntry:
    return get_task_logger().success(message, **kwargs)


def start_task(task_name: str, **kwargs) -> TaskLog:
    return get_task_logger().start_task(task_name, **kwargs)


def end_task(task_id: str, **kwargs) -> Optional[TaskLog]:
    return get_task_logger().end_task(task_id, **kwargs)


# ============================================================================
# TEST / DEMO
# ============================================================================

if __name__ == "__main__":
    print("🔥 Kraken AI Task Logging System - Demo")
    print("=" * 60)
    
    # Initialize logger
    logger_instance = get_task_logger()
    
    # Add console handler
    logger_instance.add_stream_handler(ConsoleStreamHandler(LogLevel.INFO))
    
    # Start a task
    task = logger_instance.start_task(
        task_name="port_scan",
        target="192.168.1.1",
        tool="nmap"
    )
    
    print(f"\n✅ Task started: {task.task_id}")
    
    # Log some entries
    logger_instance.info("Starting port scan", task_id=task.task_id, tool="nmap", target="192.168.1.1")
    logger_instance.success("Found open port 22 (SSH)", task_id=task.task_id, details={"port": 22, "service": "ssh"})
    logger_instance.success("Found open port 80 (HTTP)", task_id=task.task_id, details={"port": 80, "service": "http"})
    logger_instance.warning("Rate limiting detected", task_id=task.task_id)
    
    # End task
    task_log = logger_instance.end_task(task.task_id, result_summary="Found 2 open ports")
    
    print(f"\n✅ Task completed in {task_log.total_duration:.2f}s")
    
    # Get statistics
    stats = logger_instance.get_statistics()
    print(f"\n📊 Statistics: {json.dumps(stats, indent=2)}")
    
    # Export to markdown
    entries = logger_instance.get_recent_entries()
    logger_instance.export_to_markdown(entries, "/tmp/test_log.md", "Test Log Export")
    print(f"\n📝 Exported to /tmp/test_log.md")
    
    print("\n" + "=" * 60)
    print("✅ Task Logging System demo completed!")
