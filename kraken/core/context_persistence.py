#!/usr/bin/env python3
"""
Kraken AI Context Persistence System - v7.0

This module provides comprehensive context preservation and session management
to prevent loss of context during long-running penetration testing tasks.

Features:
- Automatic session state serialization
- Task checkpoint system with auto-resume
- Conversation memory with intelligent summarization
- Distributed session sync (for multi-agent scenarios)
- Context compression for memory efficiency
- Session recovery from crashes

Architecture:
- SessionManager: Main session lifecycle management
- ContextStore: Persistent context storage
- CheckpointManager: Task checkpoint and resume
- ConversationMemory: Intelligent conversation history
- StateCompressor: Efficient state serialization

Author: Kraken AI Team
Version: 7.0.0
"""

import os
import json
import time
import gzip
import hashlib
import threading
import pickle
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional, Union, Callable
from dataclasses import dataclass, field, asdict
from collections import deque
from functools import wraps
import shutil
import uuid

logger = logging.getLogger(__name__)


# ============================================================================
# CONFIGURATION
# ============================================================================

@dataclass
class ContextConfig:
    """Configuration for context persistence system"""
    base_dir: str = "./sessions"
    max_checkpoints_per_task: int = 50
    checkpoint_interval_seconds: int = 30
    max_conversation_history: int = 1000
    compress_after_mb: float = 5.0
    auto_save_interval: int = 60
    session_timeout_hours: int = 24
    enable_distributed_sync: bool = False
    redis_url: Optional[str] = None
    encryption_enabled: bool = False
    max_memory_cache_mb: int = 100


DEFAULT_CONFIG = ContextConfig()


# ============================================================================
# DATA CLASSES
# ============================================================================

@dataclass
class TaskCheckpoint:
    """Checkpoint for a specific task"""
    checkpoint_id: str
    task_id: str
    task_name: str
    timestamp: str
    progress_percent: float
    current_step: int
    total_steps: int
    state_data: Dict[str, Any]
    results_so_far: List[Dict[str, Any]]
    pending_actions: List[Dict[str, Any]]
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TaskCheckpoint':
        return cls(**data)


@dataclass
class ConversationMessage:
    """Single message in conversation history"""
    message_id: str
    role: str  # 'user', 'assistant', 'system'
    content: str
    timestamp: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    related_tasks: List[str] = field(default_factory=list)
    tools_used: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ConversationMessage':
        return cls(**data)


@dataclass
class SessionState:
    """Complete session state"""
    session_id: str
    created_at: str
    last_updated: str
    target: Optional[str] = None
    objective: Optional[str] = None
    current_phase: str = "idle"
    active_tasks: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    completed_tasks: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    discovered_findings: List[Dict[str, Any]] = field(default_factory=list)
    tool_execution_history: List[Dict[str, Any]] = field(default_factory=list)
    environment_info: Dict[str, Any] = field(default_factory=dict)
    user_preferences: Dict[str, Any] = field(default_factory=dict)
    custom_data: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SessionState':
        return cls(**data)


# ============================================================================
# STATE COMPRESSOR
# ============================================================================

class StateCompressor:
    """Efficient state compression and serialization"""
    
    @staticmethod
    def compress(data: Dict[str, Any]) -> bytes:
        """Compress dictionary data to gzipped bytes"""
        json_str = json.dumps(data, default=str)
        return gzip.compress(json_str.encode('utf-8'))
    
    @staticmethod
    def decompress(compressed_data: bytes) -> Dict[str, Any]:
        """Decompress gzipped bytes to dictionary"""
        json_str = gzip.decompress(compressed_data).decode('utf-8')
        return json.loads(json_str)
    
    @staticmethod
    def calculate_size_mb(data: Dict[str, Any]) -> float:
        """Calculate approximate size of data in MB"""
        json_str = json.dumps(data, default=str)
        return len(json_str.encode('utf-8')) / (1024 * 1024)
    
    @staticmethod
    def hash_state(data: Dict[str, Any]) -> str:
        """Generate hash of state for change detection"""
        json_str = json.dumps(data, sort_keys=True, default=str)
        return hashlib.sha256(json_str.encode()).hexdigest()[:16]


# ============================================================================
# CONTEXT STORE
# ============================================================================

class ContextStore:
    """Persistent context storage with file and memory backends"""
    
    def __init__(self, config: ContextConfig = DEFAULT_CONFIG):
        self.config = config
        self.base_dir = Path(config.base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        
        # In-memory cache
        self._memory_cache: Dict[str, Any] = {}
        self._cache_lock = threading.Lock()
        self._cache_timestamps: Dict[str, float] = {}
        
        # Initialize subdirectories
        (self.base_dir / "sessions").mkdir(exist_ok=True)
        (self.base_dir / "checkpoints").mkdir(exist_ok=True)
        (self.base_dir / "conversations").mkdir(exist_ok=True)
        (self.base_dir / "findings").mkdir(exist_ok=True)
        (self.base_dir / "logs").mkdir(exist_ok=True)
        
        logger.info(f"🗄️ ContextStore initialized at {self.base_dir}")
    
    def _get_file_path(self, category: str, key: str, compressed: bool = False) -> Path:
        """Get file path for a category and key"""
        ext = ".json.gz" if compressed else ".json"
        return self.base_dir / category / f"{key}{ext}"
    
    def save(self, category: str, key: str, data: Dict[str, Any], compress: bool = None) -> bool:
        """Save data to persistent storage"""
        try:
            # Auto-compress large data
            if compress is None:
                compress = StateCompressor.calculate_size_mb(data) > self.config.compress_after_mb
            
            file_path = self._get_file_path(category, key, compress)
            
            if compress:
                with open(file_path, 'wb') as f:
                    f.write(StateCompressor.compress(data))
            else:
                with open(file_path, 'w') as f:
                    json.dump(data, f, indent=2, default=str)
            
            # Update memory cache
            with self._cache_lock:
                cache_key = f"{category}/{key}"
                self._memory_cache[cache_key] = data
                self._cache_timestamps[cache_key] = time.time()
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to save {category}/{key}: {e}")
            return False
    
    def load(self, category: str, key: str) -> Optional[Dict[str, Any]]:
        """Load data from persistent storage"""
        try:
            # Check memory cache first
            cache_key = f"{category}/{key}"
            with self._cache_lock:
                if cache_key in self._memory_cache:
                    return self._memory_cache[cache_key]
            
            # Try compressed first, then uncompressed
            for compressed in [True, False]:
                file_path = self._get_file_path(category, key, compressed)
                if file_path.exists():
                    if compressed:
                        with open(file_path, 'rb') as f:
                            data = StateCompressor.decompress(f.read())
                    else:
                        with open(file_path, 'r') as f:
                            data = json.load(f)
                    
                    # Update memory cache
                    with self._cache_lock:
                        self._memory_cache[cache_key] = data
                        self._cache_timestamps[cache_key] = time.time()
                    
                    return data
            
            return None
            
        except Exception as e:
            logger.error(f"❌ Failed to load {category}/{key}: {e}")
            return None
    
    def delete(self, category: str, key: str) -> bool:
        """Delete data from storage"""
        try:
            # Delete from disk
            for compressed in [True, False]:
                file_path = self._get_file_path(category, key, compressed)
                if file_path.exists():
                    file_path.unlink()
            
            # Remove from cache
            cache_key = f"{category}/{key}"
            with self._cache_lock:
                self._memory_cache.pop(cache_key, None)
                self._cache_timestamps.pop(cache_key, None)
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to delete {category}/{key}: {e}")
            return False
    
    def list_keys(self, category: str) -> List[str]:
        """List all keys in a category"""
        category_dir = self.base_dir / category
        if not category_dir.exists():
            return []
        
        keys = []
        for file_path in category_dir.glob("*"):
            key = file_path.stem
            if key.endswith(".json"):
                key = key[:-5]  # Remove .json suffix from .json.gz files
            if key not in keys:
                keys.append(key)
        
        return keys
    
    def cleanup_old_cache(self, max_age_seconds: int = 3600):
        """Remove old entries from memory cache"""
        current_time = time.time()
        with self._cache_lock:
            keys_to_remove = [
                key for key, timestamp in self._cache_timestamps.items()
                if current_time - timestamp > max_age_seconds
            ]
            for key in keys_to_remove:
                self._memory_cache.pop(key, None)
                self._cache_timestamps.pop(key, None)
        
        logger.debug(f"🧹 Cleaned up {len(keys_to_remove)} old cache entries")


# ============================================================================
# CHECKPOINT MANAGER
# ============================================================================

class CheckpointManager:
    """Manage task checkpoints for resumable operations"""
    
    def __init__(self, store: ContextStore, config: ContextConfig = DEFAULT_CONFIG):
        self.store = store
        self.config = config
        self._checkpoint_lock = threading.Lock()
    
    def create_checkpoint(
        self,
        task_id: str,
        task_name: str,
        current_step: int,
        total_steps: int,
        state_data: Dict[str, Any],
        results_so_far: List[Dict[str, Any]] = None,
        pending_actions: List[Dict[str, Any]] = None,
        metadata: Dict[str, Any] = None
    ) -> TaskCheckpoint:
        """Create a new checkpoint for a task"""
        checkpoint = TaskCheckpoint(
            checkpoint_id=f"chk_{task_id}_{int(time.time())}_{uuid.uuid4().hex[:6]}",
            task_id=task_id,
            task_name=task_name,
            timestamp=datetime.now().isoformat(),
            progress_percent=(current_step / total_steps * 100) if total_steps > 0 else 0,
            current_step=current_step,
            total_steps=total_steps,
            state_data=state_data,
            results_so_far=results_so_far or [],
            pending_actions=pending_actions or [],
            metadata=metadata or {}
        )
        
        with self._checkpoint_lock:
            # Save checkpoint
            self.store.save("checkpoints", checkpoint.checkpoint_id, checkpoint.to_dict())
            
            # Update task checkpoint index
            index = self.store.load("checkpoints", f"index_{task_id}") or {"checkpoints": []}
            index["checkpoints"].append(checkpoint.checkpoint_id)
            index["latest"] = checkpoint.checkpoint_id
            index["last_updated"] = checkpoint.timestamp
            
            # Limit checkpoint count
            if len(index["checkpoints"]) > self.config.max_checkpoints_per_task:
                old_checkpoints = index["checkpoints"][:-self.config.max_checkpoints_per_task]
                for old_id in old_checkpoints:
                    self.store.delete("checkpoints", old_id)
                index["checkpoints"] = index["checkpoints"][-self.config.max_checkpoints_per_task:]
            
            self.store.save("checkpoints", f"index_{task_id}", index)
        
        logger.info(f"✅ Checkpoint created: {checkpoint.checkpoint_id} ({checkpoint.progress_percent:.1f}%)")
        return checkpoint
    
    def get_latest_checkpoint(self, task_id: str) -> Optional[TaskCheckpoint]:
        """Get the latest checkpoint for a task"""
        index = self.store.load("checkpoints", f"index_{task_id}")
        if not index or "latest" not in index:
            return None
        
        data = self.store.load("checkpoints", index["latest"])
        if data:
            return TaskCheckpoint.from_dict(data)
        return None
    
    def get_all_checkpoints(self, task_id: str) -> List[TaskCheckpoint]:
        """Get all checkpoints for a task"""
        index = self.store.load("checkpoints", f"index_{task_id}")
        if not index:
            return []
        
        checkpoints = []
        for checkpoint_id in index.get("checkpoints", []):
            data = self.store.load("checkpoints", checkpoint_id)
            if data:
                checkpoints.append(TaskCheckpoint.from_dict(data))
        
        return checkpoints
    
    def delete_task_checkpoints(self, task_id: str) -> bool:
        """Delete all checkpoints for a task"""
        index = self.store.load("checkpoints", f"index_{task_id}")
        if not index:
            return True
        
        for checkpoint_id in index.get("checkpoints", []):
            self.store.delete("checkpoints", checkpoint_id)
        
        self.store.delete("checkpoints", f"index_{task_id}")
        return True


# ============================================================================
# CONVERSATION MEMORY
# ============================================================================

class ConversationMemory:
    """Intelligent conversation history management"""
    
    def __init__(self, store: ContextStore, session_id: str, config: ContextConfig = DEFAULT_CONFIG):
        self.store = store
        self.session_id = session_id
        self.config = config
        self._messages: deque = deque(maxlen=config.max_conversation_history)
        self._lock = threading.Lock()
        
        # Load existing conversation
        self._load_conversation()
    
    def _load_conversation(self):
        """Load conversation from storage"""
        data = self.store.load("conversations", self.session_id)
        if data and "messages" in data:
            for msg_data in data["messages"]:
                self._messages.append(ConversationMessage.from_dict(msg_data))
    
    def _save_conversation(self):
        """Save conversation to storage"""
        data = {
            "session_id": self.session_id,
            "message_count": len(self._messages),
            "last_updated": datetime.now().isoformat(),
            "messages": [msg.to_dict() for msg in self._messages]
        }
        self.store.save("conversations", self.session_id, data)
    
    def add_message(
        self,
        role: str,
        content: str,
        related_tasks: List[str] = None,
        tools_used: List[str] = None,
        metadata: Dict[str, Any] = None
    ) -> ConversationMessage:
        """Add a message to conversation history"""
        message = ConversationMessage(
            message_id=f"msg_{uuid.uuid4().hex[:12]}",
            role=role,
            content=content,
            timestamp=datetime.now().isoformat(),
            metadata=metadata or {},
            related_tasks=related_tasks or [],
            tools_used=tools_used or []
        )
        
        with self._lock:
            self._messages.append(message)
            self._save_conversation()
        
        return message
    
    def get_recent_messages(self, count: int = 20) -> List[ConversationMessage]:
        """Get recent messages"""
        with self._lock:
            return list(self._messages)[-count:]
    
    def get_context_summary(self, max_tokens: int = 2000) -> str:
        """Generate a summary of conversation context"""
        recent = self.get_recent_messages(50)
        
        # Build context summary
        summary_parts = []
        
        # Extract key information
        targets_mentioned = set()
        tools_used = set()
        findings = []
        
        for msg in recent:
            tools_used.update(msg.tools_used)
            
            # Extract targets from content (simple heuristic)
            if 'target' in msg.content.lower() or 'scanning' in msg.content.lower():
                summary_parts.append(f"[{msg.role}]: {msg.content[:200]}...")
        
        summary = f"""
=== Session Context Summary ===
Session ID: {self.session_id}
Total Messages: {len(self._messages)}
Recent Activity: {len(recent)} messages

Tools Used: {', '.join(tools_used) if tools_used else 'None'}

Recent Conversation:
{chr(10).join(summary_parts[-10:])}
"""
        return summary
    
    def search_messages(self, query: str, limit: int = 10) -> List[ConversationMessage]:
        """Search messages by content"""
        query_lower = query.lower()
        matches = []
        
        with self._lock:
            for msg in self._messages:
                if query_lower in msg.content.lower():
                    matches.append(msg)
                    if len(matches) >= limit:
                        break
        
        return matches
    
    def clear(self):
        """Clear conversation history"""
        with self._lock:
            self._messages.clear()
            self.store.delete("conversations", self.session_id)


# ============================================================================
# SESSION MANAGER
# ============================================================================

class SessionManager:
    """Main session lifecycle management"""
    
    def __init__(self, config: ContextConfig = DEFAULT_CONFIG):
        self.config = config
        self.store = ContextStore(config)
        self._current_session: Optional[SessionState] = None
        self._checkpoint_manager: Optional[CheckpointManager] = None
        self._conversation_memory: Optional[ConversationMemory] = None
        self._auto_save_thread: Optional[threading.Thread] = None
        self._running = False
        self._lock = threading.Lock()
    
    def create_session(
        self,
        target: Optional[str] = None,
        objective: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> SessionState:
        """Create a new session"""
        session_id = session_id or f"sess_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        
        session = SessionState(
            session_id=session_id,
            created_at=datetime.now().isoformat(),
            last_updated=datetime.now().isoformat(),
            target=target,
            objective=objective,
            current_phase="initialized"
        )
        
        with self._lock:
            self._current_session = session
            self._checkpoint_manager = CheckpointManager(self.store, self.config)
            self._conversation_memory = ConversationMemory(self.store, session_id, self.config)
            
            # Save session
            self.store.save("sessions", session_id, session.to_dict())
        
        # Start auto-save
        self._start_auto_save()
        
        logger.info(f"🚀 Session created: {session_id}")
        return session
    
    def load_session(self, session_id: str) -> Optional[SessionState]:
        """Load an existing session"""
        data = self.store.load("sessions", session_id)
        if not data:
            logger.warning(f"⚠️ Session not found: {session_id}")
            return None
        
        session = SessionState.from_dict(data)
        
        with self._lock:
            self._current_session = session
            self._checkpoint_manager = CheckpointManager(self.store, self.config)
            self._conversation_memory = ConversationMemory(self.store, session_id, self.config)
        
        # Start auto-save
        self._start_auto_save()
        
        logger.info(f"📂 Session loaded: {session_id}")
        return session
    
    def get_or_create_session(
        self,
        session_id: Optional[str] = None,
        target: Optional[str] = None,
        objective: Optional[str] = None
    ) -> SessionState:
        """Get existing session or create new one"""
        if session_id:
            session = self.load_session(session_id)
            if session:
                return session
        
        return self.create_session(target=target, objective=objective, session_id=session_id)
    
    @property
    def current_session(self) -> Optional[SessionState]:
        """Get current session"""
        return self._current_session
    
    @property
    def checkpoints(self) -> Optional[CheckpointManager]:
        """Get checkpoint manager"""
        return self._checkpoint_manager
    
    @property
    def conversation(self) -> Optional[ConversationMemory]:
        """Get conversation memory"""
        return self._conversation_memory
    
    def update_session(self, **kwargs) -> bool:
        """Update session state"""
        if not self._current_session:
            return False
        
        with self._lock:
            for key, value in kwargs.items():
                if hasattr(self._current_session, key):
                    setattr(self._current_session, key, value)
            
            self._current_session.last_updated = datetime.now().isoformat()
            self.store.save("sessions", self._current_session.session_id, self._current_session.to_dict())
        
        return True
    
    def add_finding(self, finding: Dict[str, Any]) -> bool:
        """Add a finding to the session"""
        if not self._current_session:
            return False
        
        finding["timestamp"] = datetime.now().isoformat()
        finding["finding_id"] = f"find_{uuid.uuid4().hex[:8]}"
        
        with self._lock:
            self._current_session.discovered_findings.append(finding)
            self._current_session.last_updated = datetime.now().isoformat()
            self.store.save("sessions", self._current_session.session_id, self._current_session.to_dict())
        
        return True
    
    def add_tool_execution(self, tool: str, result: Dict[str, Any]) -> bool:
        """Add tool execution to history"""
        if not self._current_session:
            return False
        
        execution = {
            "tool": tool,
            "timestamp": datetime.now().isoformat(),
            "success": result.get("success", False),
            "execution_time": result.get("execution_time", 0),
            "summary": result.get("stdout", "")[:500] if result.get("stdout") else ""
        }
        
        with self._lock:
            self._current_session.tool_execution_history.append(execution)
            
            # Keep only last 500 executions
            if len(self._current_session.tool_execution_history) > 500:
                self._current_session.tool_execution_history = self._current_session.tool_execution_history[-500:]
            
            self._current_session.last_updated = datetime.now().isoformat()
        
        return True
    
    def save_session(self) -> bool:
        """Manually save current session"""
        if not self._current_session:
            return False
        
        with self._lock:
            self._current_session.last_updated = datetime.now().isoformat()
            return self.store.save("sessions", self._current_session.session_id, self._current_session.to_dict())
    
    def close_session(self) -> bool:
        """Close current session"""
        self._running = False
        
        if self._current_session:
            self.save_session()
            logger.info(f"🔒 Session closed: {self._current_session.session_id}")
        
        with self._lock:
            self._current_session = None
            self._checkpoint_manager = None
            self._conversation_memory = None
        
        return True
    
    def list_sessions(self) -> List[Dict[str, Any]]:
        """List all available sessions"""
        sessions = []
        for session_id in self.store.list_keys("sessions"):
            data = self.store.load("sessions", session_id)
            if data:
                sessions.append({
                    "session_id": data.get("session_id"),
                    "created_at": data.get("created_at"),
                    "last_updated": data.get("last_updated"),
                    "target": data.get("target"),
                    "objective": data.get("objective"),
                    "current_phase": data.get("current_phase")
                })
        
        # Sort by last_updated descending
        sessions.sort(key=lambda x: x.get("last_updated", ""), reverse=True)
        return sessions
    
    def delete_session(self, session_id: str) -> bool:
        """Delete a session and all its data"""
        # Delete session data
        self.store.delete("sessions", session_id)
        self.store.delete("conversations", session_id)
        
        # Delete checkpoints
        checkpoint_manager = CheckpointManager(self.store, self.config)
        # Note: Would need task IDs to delete checkpoints
        
        logger.info(f"🗑️ Session deleted: {session_id}")
        return True
    
    def _start_auto_save(self):
        """Start auto-save background thread"""
        if self._auto_save_thread and self._auto_save_thread.is_alive():
            return
        
        self._running = True
        self._auto_save_thread = threading.Thread(target=self._auto_save_loop, daemon=True)
        self._auto_save_thread.start()
    
    def _auto_save_loop(self):
        """Background auto-save loop"""
        while self._running and self._current_session:
            time.sleep(self.config.auto_save_interval)
            if self._current_session:
                self.save_session()
                logger.debug(f"💾 Auto-saved session: {self._current_session.session_id}")


# ============================================================================
# DECORATORS FOR CHECKPOINTED OPERATIONS
# ============================================================================

def checkpointed(task_name: str, checkpoint_interval: int = 1):
    """Decorator to automatically checkpoint long-running operations"""
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            # Get session manager from self if available
            session_manager = getattr(self, 'session_manager', None)
            if not session_manager or not session_manager.checkpoints:
                return func(self, *args, **kwargs)
            
            task_id = f"{task_name}_{int(time.time())}"
            step = 0
            
            # Check for existing checkpoint to resume
            checkpoint = session_manager.checkpoints.get_latest_checkpoint(task_id)
            if checkpoint:
                logger.info(f"🔄 Resuming from checkpoint: {checkpoint.checkpoint_id}")
                step = checkpoint.current_step
                # Could restore state_data here if needed
            
            # Call the original function with checkpoint capability
            result = func(self, *args, task_id=task_id, start_step=step, **kwargs)
            
            return result
        
        return wrapper
    return decorator


# ============================================================================
# GLOBAL SESSION MANAGER INSTANCE
# ============================================================================

# Global session manager (can be configured at startup)
_global_session_manager: Optional[SessionManager] = None


def get_session_manager(config: ContextConfig = None) -> SessionManager:
    """Get or create global session manager"""
    global _global_session_manager
    if _global_session_manager is None:
        _global_session_manager = SessionManager(config or DEFAULT_CONFIG)
    return _global_session_manager


def init_session_manager(config: ContextConfig = None) -> SessionManager:
    """Initialize global session manager with custom config"""
    global _global_session_manager
    _global_session_manager = SessionManager(config or DEFAULT_CONFIG)
    return _global_session_manager


# ============================================================================
# CONVENIENCE FUNCTIONS
# ============================================================================

def create_session(target: str = None, objective: str = None) -> SessionState:
    """Convenience function to create a new session"""
    return get_session_manager().create_session(target=target, objective=objective)


def load_session(session_id: str) -> Optional[SessionState]:
    """Convenience function to load a session"""
    return get_session_manager().load_session(session_id)


def get_current_session() -> Optional[SessionState]:
    """Convenience function to get current session"""
    return get_session_manager().current_session


def save_checkpoint(task_id: str, task_name: str, current_step: int, total_steps: int, state: Dict[str, Any]) -> Optional[TaskCheckpoint]:
    """Convenience function to save a checkpoint"""
    manager = get_session_manager()
    if manager.checkpoints:
        return manager.checkpoints.create_checkpoint(
            task_id=task_id,
            task_name=task_name,
            current_step=current_step,
            total_steps=total_steps,
            state_data=state
        )
    return None


def get_context_summary() -> str:
    """Convenience function to get context summary"""
    manager = get_session_manager()
    if manager.conversation:
        return manager.conversation.get_context_summary()
    return "No active session"


# ============================================================================
# TEST / DEMO
# ============================================================================

if __name__ == "__main__":
    print("🔥 Kraken AI Context Persistence System - Demo")
    print("=" * 60)
    
    # Create a test session
    manager = get_session_manager()
    session = manager.create_session(
        target="example.com",
        objective="comprehensive penetration test"
    )
    
    print(f"✅ Session created: {session.session_id}")
    
    # Add some conversation
    manager.conversation.add_message(
        role="user",
        content="Scan example.com for vulnerabilities",
        tools_used=["nmap", "nuclei"]
    )
    
    manager.conversation.add_message(
        role="assistant",
        content="Starting comprehensive scan of example.com...",
        tools_used=["nmap"]
    )
    
    # Create a checkpoint
    checkpoint = manager.checkpoints.create_checkpoint(
        task_id="scan_001",
        task_name="port_scan",
        current_step=5,
        total_steps=10,
        state_data={"target": "example.com", "ports_found": [22, 80, 443]},
        results_so_far=[{"port": 22, "service": "ssh"}]
    )
    
    print(f"✅ Checkpoint created: {checkpoint.checkpoint_id}")
    
    # Get context summary
    summary = manager.conversation.get_context_summary()
    print("\n📋 Context Summary:")
    print(summary)
    
    # List sessions
    sessions = manager.list_sessions()
    print(f"\n📂 Available sessions: {len(sessions)}")
    
    # Close session
    manager.close_session()
    print("\n✅ Session closed successfully")
    
    print("\n" + "=" * 60)
    print("✅ Context Persistence System demo completed!")
