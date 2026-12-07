#!/usr/bin/env python3
"""
Kraken AI Command Awareness Engine - v4.6.1

Comprehensive awareness system that tracks all commands executed, monitors
background tasks, correlates results, and enables intelligent backtracking.

Features:
- Full command history tracking with correlation
- Background task monitoring with completion detection
- Automatic result analysis when tasks complete
- Intelligent backtracking for steps that need to be remade
- Cross-tool dependency tracking
- AI-driven insight generation from completed tasks

Author: Kraken AI Team
Version: 4.6.1.0
"""

import os
import json
import time
import uuid
import hashlib
import threading
import logging
import queue
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable, Set, Tuple
from dataclasses import dataclass, field, asdict
from collections import deque, defaultdict
from enum import Enum
import subprocess
import psutil

logger = logging.getLogger(__name__)


# ============================================================================
# ENUMS AND CONFIGURATION
# ============================================================================

class CommandStatus(Enum):
    """Status of a command"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"
    BACKGROUND = "background"


class TaskPriority(Enum):
    """Priority levels for tasks"""
    CRITICAL = 1
    HIGH = 2
    MEDIUM = 3
    LOW = 4
    BACKGROUND = 5


class DependencyType(Enum):
    """Types of task dependencies"""
    REQUIRES_OUTPUT = "requires_output"  # Needs output from another task
    REQUIRES_COMPLETION = "requires_completion"  # Needs task to complete first
    SHARES_TARGET = "shares_target"  # Working on same target
    SEQUENTIAL = "sequential"  # Must run in sequence
    PARALLEL = "parallel"  # Can run in parallel


@dataclass
class AwarenessConfig:
    """Configuration for awareness engine"""
    base_dir: str = "./awareness"
    max_command_history: int = 10000
    max_background_tasks: int = 50
    background_check_interval: float = 2.0
    result_analysis_enabled: bool = True
    auto_backtrack_enabled: bool = True
    correlation_window_seconds: int = 300
    persist_on_shutdown: bool = True
    max_insights_per_task: int = 10


DEFAULT_AWARENESS_CONFIG = AwarenessConfig()


# ============================================================================
# DATA CLASSES
# ============================================================================

@dataclass
class CommandRecord:
    """Record of an executed command"""
    command_id: str
    command: str
    tool: str
    target: Optional[str]
    status: CommandStatus
    started_at: str
    completed_at: Optional[str] = None
    pid: Optional[int] = None
    return_code: Optional[int] = None
    execution_time: Optional[float] = None
    stdout_summary: str = ""
    stderr_summary: str = ""
    result_hash: Optional[str] = None
    parent_task_id: Optional[str] = None
    dependencies: List[str] = field(default_factory=list)
    dependents: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    insights: List[str] = field(default_factory=list)
    needs_backtrack: bool = False
    backtrack_reason: Optional[str] = None
    correlation_score: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data['status'] = self.status.value
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CommandRecord':
        data['status'] = CommandStatus(data['status'])
        return cls(**data)


@dataclass
class BackgroundTask:
    """Represents a background/long-running task"""
    task_id: str
    command_id: str
    command: str
    tool: str
    target: Optional[str]
    started_at: str
    pid: int
    status: CommandStatus = CommandStatus.BACKGROUND
    last_check: Optional[str] = None
    check_count: int = 0
    stdout_buffer: str = ""
    stderr_buffer: str = ""
    progress_percent: float = 0.0
    expected_duration: Optional[int] = None
    output_file: Optional[str] = None
    callbacks: List[str] = field(default_factory=list)  # Callback task IDs
    analysis_pending: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data['status'] = self.status.value
        return data


@dataclass
class CorrelationCluster:
    """Group of correlated commands"""
    cluster_id: str
    command_ids: List[str]
    target: Optional[str]
    tool_chain: List[str]
    created_at: str
    correlation_type: str  # "target", "tool_sequence", "temporal"
    score: float = 0.0
    insights: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class BacktrackAction:
    """Action to take when backtracking"""
    action_id: str
    original_command_id: str
    reason: str
    new_command: str
    priority: TaskPriority
    created_at: str
    executed: bool = False
    executed_at: Optional[str] = None
    result_command_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data['priority'] = self.priority.value
        return data


# ============================================================================
# RESULT ANALYZER
# ============================================================================

class ResultAnalyzer:
    """Analyzes results from completed commands to extract insights"""
    
    # Tool-specific patterns for extracting insights
    TOOL_PATTERNS = {
        "nmap": {
            "open_ports": r"(\d+)/(?:tcp|udp)\s+open",
            "services": r"(\d+)/(?:tcp|udp)\s+open\s+(\w+)",
            "os_match": r"OS details?:\s*(.+)",
            "vulnerabilities": r"(\|_?\s*CVE-\d{4}-\d+)",
        },
        "sqlmap": {
            "injectable": r"Parameter\s+'([^']+)'\s+(?:is|appears to be)\s+(\w+)\s+injectable",
            "dbms": r"back-end DBMS:\s*(.+)",
            "databases": r"available databases\s*\[(\d+)\]",
            "tables": r"Database:\s*(\w+)\s*\[(\d+)\s+tables?\]",
            "dumped": r"dumped to\s+'([^']+)'",
        },
        "nuclei": {
            "findings": r"\[([^\]]+)\]\s+\[([^\]]+)\]\s+\[([^\]]+)\]\s+(.+)",
            "critical": r"\[critical\]",
            "high": r"\[high\]",
            "medium": r"\[medium\]",
        },
        "gobuster": {
            "found_paths": r"\/([^\s]+)\s+\(Status:\s*(\d+)\)",
            "directories": r"\/([^\s]+)\/\s+\(Status:\s*301\)",
        },
        "ffuf": {
            "found": r"(\S+)\s+\[Status:\s*(\d+),\s*Size:\s*(\d+)",
        },
        "nikto": {
            "vulnerabilities": r"\+\s+(OSVDB-\d+|CVE-\d{4}-\d+):\s+(.+)",
            "interesting": r"\+\s+(.+:\s+.+)",
        },
        "hydra": {
            "credentials": r"\[(\d+)\]\[(\w+)\]\s+host:\s*(\S+)\s+login:\s*(\S+)\s+password:\s*(\S+)",
        },
        "subfinder": {
            "subdomains": r"^([a-zA-Z0-9][-a-zA-Z0-9]*\.)+[a-zA-Z]{2,}$",
        },
        "amass": {
            "subdomains": r"^([a-zA-Z0-9][-a-zA-Z0-9]*\.)+[a-zA-Z]{2,}$",
            "asn_info": r"ASN:\s*(\d+)",
        }
    }

    def __init__(self):
        self.insight_cache: Dict[str, List[str]] = {}

    def analyze(self, command_record: CommandRecord) -> List[str]:
        """Analyze command result and extract insights"""
        insights = []
        tool = command_record.tool.lower()
        output = command_record.stdout_summary + "\n" + command_record.stderr_summary

        # Get tool-specific patterns
        patterns = self.TOOL_PATTERNS.get(tool, {})
        
        # Apply patterns
        for pattern_name, pattern in patterns.items():
            matches = re.findall(pattern, output, re.MULTILINE | re.IGNORECASE)
            if matches:
                if pattern_name == "open_ports":
                    ports = list(set(matches))
                    insights.append(f"Found {len(ports)} open ports: {', '.join(ports[:10])}")
                elif pattern_name == "services":
                    services = list(set(matches))[:5]
                    for port, service in services:
                        insights.append(f"Port {port} running {service}")
                elif pattern_name == "injectable":
                    for param, vuln_type in matches:
                        insights.append(f"SQL Injection found: parameter '{param}' ({vuln_type})")
                elif pattern_name == "critical" or pattern_name == "high":
                    count = len(matches)
                    insights.append(f"Found {count} {pattern_name} severity findings")
                elif pattern_name == "found_paths" or pattern_name == "found":
                    insights.append(f"Discovered {len(matches)} paths/endpoints")
                elif pattern_name == "credentials":
                    for match in matches[:3]:
                        insights.append(f"Credential found: {match[3]}:{match[4][:4]}*** on {match[2]}")
                elif pattern_name == "subdomains":
                    insights.append(f"Found {len(matches)} subdomains")

        # Generic analysis
        if command_record.return_code == 0:
            if command_record.execution_time is not None:
                insights.append(f"Command completed successfully in {command_record.execution_time:.1f}s")
            else:
                insights.append("Command completed successfully")
        else:
            insights.append(f"Command exited with code {command_record.return_code}")

        # Check for common error patterns
        if "permission denied" in output.lower():
            insights.append("Permission issues detected - may need elevated privileges")
        if "timeout" in output.lower() or "timed out" in output.lower():
            insights.append("Timeout occurred - target may be slow or blocking")
        if "rate limit" in output.lower():
            insights.append("Rate limiting detected - consider reducing scan speed")
        if "connection refused" in output.lower():
            insights.append("Connection refused - service may be down or filtered")

        # Cache insights
        self.insight_cache[command_record.command_id] = insights

        return insights

    def suggest_follow_up(self, command_record: CommandRecord) -> List[Dict[str, Any]]:
        """Suggest follow-up actions based on results"""
        suggestions = []
        tool = command_record.tool.lower()
        output = command_record.stdout_summary

        # Nmap follow-ups
        if tool == "nmap":
            if "80/tcp" in output or "443/tcp" in output:
                suggestions.append({
                    "tool": "nuclei",
                    "reason": "Web service detected, run vulnerability scan",
                    "priority": TaskPriority.HIGH
                })
                suggestions.append({
                    "tool": "gobuster",
                    "reason": "Web service detected, enumerate directories",
                    "priority": TaskPriority.MEDIUM
                })
            if "22/tcp" in output:
                suggestions.append({
                    "tool": "hydra",
                    "reason": "SSH detected, test for weak credentials",
                    "priority": TaskPriority.LOW
                })
            if "3306/tcp" in output or "1433/tcp" in output:
                suggestions.append({
                    "tool": "sqlmap",
                    "reason": "Database port detected, test for SQL injection",
                    "priority": TaskPriority.HIGH
                })

        # Gobuster/ffuf follow-ups
        elif tool in ["gobuster", "ffuf", "feroxbuster"]:
            if "admin" in output.lower() or "login" in output.lower():
                suggestions.append({
                    "tool": "hydra",
                    "reason": "Login page found, test for weak credentials",
                    "priority": TaskPriority.MEDIUM
                })
            if "api" in output.lower() or "v1" in output.lower():
                suggestions.append({
                    "tool": "arjun",
                    "reason": "API endpoint found, discover parameters",
                    "priority": TaskPriority.HIGH
                })

        # Subfinder/amass follow-ups
        elif tool in ["subfinder", "amass"]:
            suggestions.append({
                "tool": "httpx",
                "reason": "Subdomains found, probe for live hosts",
                "priority": TaskPriority.HIGH
            })

        return suggestions


# ============================================================================
# BACKTRACK ENGINE
# ============================================================================

class BacktrackEngine:
    """Manages intelligent backtracking when tasks need to be remade"""

    # Patterns that indicate a task should be retried with different parameters
    RETRY_PATTERNS = {
        "timeout": {
            "patterns": ["timeout", "timed out", "connection timeout"],
            "action": "increase_timeout",
            "param_changes": {"timeout": "multiply_2"}
        },
        "rate_limit": {
            "patterns": ["rate limit", "too many requests", "429"],
            "action": "reduce_rate",
            "param_changes": {"rate": "divide_2", "threads": "divide_2"}
        },
        "permission_denied": {
            "patterns": ["permission denied", "access denied", "forbidden"],
            "action": "try_alternative",
            "param_changes": {}
        },
        "connection_refused": {
            "patterns": ["connection refused", "no route to host"],
            "action": "wait_and_retry",
            "param_changes": {"delay": "add_5"}
        },
        "incomplete_results": {
            "patterns": ["partial", "incomplete", "interrupted"],
            "action": "resume_from_checkpoint",
            "param_changes": {}
        }
    }

    def __init__(self, config: AwarenessConfig = DEFAULT_AWARENESS_CONFIG):
        self.config = config
        self.backtrack_queue: queue.PriorityQueue = queue.PriorityQueue()
        self.backtrack_history: List[BacktrackAction] = []
        self._lock = threading.Lock()

    def should_backtrack(self, command_record: CommandRecord) -> Tuple[bool, Optional[str]]:
        """Determine if a command should trigger backtracking"""
        output = (command_record.stdout_summary + " " + command_record.stderr_summary).lower()
        
        for reason, config in self.RETRY_PATTERNS.items():
            for pattern in config["patterns"]:
                if pattern in output:
                    return True, reason
        
        # Check for failed status
        if command_record.status == CommandStatus.FAILED:
            return True, "failed_execution"
        
        # Check for timeout
        if command_record.status == CommandStatus.TIMEOUT:
            return True, "timeout"
        
        return False, None

    def create_backtrack_action(
        self,
        command_record: CommandRecord,
        reason: str
    ) -> Optional[BacktrackAction]:
        """Create a backtrack action for a command"""
        action_config = self.RETRY_PATTERNS.get(reason, {})
        new_command = self._modify_command(command_record.command, action_config)
        
        if new_command == command_record.command:
            # No modification possible
            return None
        
        action = BacktrackAction(
            action_id=f"backtrack_{uuid.uuid4().hex[:8]}",
            original_command_id=command_record.command_id,
            reason=reason,
            new_command=new_command,
            priority=TaskPriority.HIGH,
            created_at=datetime.now().isoformat()
        )
        
        with self._lock:
            self.backtrack_history.append(action)
            self.backtrack_queue.put((action.priority.value, action))
        
        return action

    def _modify_command(self, command: str, config: Dict[str, Any]) -> str:
        """Modify command based on backtrack configuration"""
        modified = command
        param_changes = config.get("param_changes", {})
        
        for param, change in param_changes.items():
            if change == "multiply_2":
                # Find and double numeric parameter
                pattern = rf"--{param}[=\s]+(\d+)"
                match = re.search(pattern, modified)
                if match:
                    old_val = int(match.group(1))
                    modified = re.sub(pattern, f"--{param} {old_val * 2}", modified)
            elif change == "divide_2":
                pattern = rf"--{param}[=\s]+(\d+)"
                match = re.search(pattern, modified)
                if match:
                    old_val = int(match.group(1))
                    modified = re.sub(pattern, f"--{param} {max(1, old_val // 2)}", modified)
            elif change == "add_5":
                pattern = rf"--{param}[=\s]+(\d+)"
                match = re.search(pattern, modified)
                if match:
                    old_val = int(match.group(1))
                    modified = re.sub(pattern, f"--{param} {old_val + 5}", modified)
        
        return modified

    def get_next_backtrack(self) -> Optional[BacktrackAction]:
        """Get next backtrack action from queue"""
        try:
            _, action = self.backtrack_queue.get_nowait()
            return action
        except queue.Empty:
            return None

    def get_pending_backtracks(self) -> List[BacktrackAction]:
        """Get all pending backtrack actions"""
        pending = []
        with self._lock:
            for action in self.backtrack_history:
                if not action.executed:
                    pending.append(action)
        return pending


# ============================================================================
# CORRELATION ENGINE
# ============================================================================

class CorrelationEngine:
    """Correlates commands and finds relationships"""

    def __init__(self, config: AwarenessConfig = DEFAULT_AWARENESS_CONFIG):
        self.config = config
        self.clusters: Dict[str, CorrelationCluster] = {}
        self._lock = threading.Lock()

    def correlate(self, commands: List[CommandRecord]) -> List[CorrelationCluster]:
        """Find correlation clusters among commands"""
        clusters = []
        
        # Cluster by target
        target_groups: Dict[str, List[CommandRecord]] = defaultdict(list)
        for cmd in commands:
            if cmd.target:
                target_groups[cmd.target].append(cmd)
        
        for target, cmds in target_groups.items():
            if len(cmds) > 1:
                cluster = CorrelationCluster(
                    cluster_id=f"cluster_target_{hashlib.md5(target.encode()).hexdigest()[:8]}",
                    command_ids=[c.command_id for c in cmds],
                    target=target,
                    tool_chain=[c.tool for c in cmds],
                    created_at=datetime.now().isoformat(),
                    correlation_type="target",
                    score=self._calculate_correlation_score(cmds)
                )
                clusters.append(cluster)
        
        # Cluster by temporal proximity
        temporal_clusters = self._find_temporal_clusters(commands)
        clusters.extend(temporal_clusters)
        
        # Store clusters
        with self._lock:
            for cluster in clusters:
                self.clusters[cluster.cluster_id] = cluster
        
        return clusters

    def _find_temporal_clusters(self, commands: List[CommandRecord]) -> List[CorrelationCluster]:
        """Find commands that were executed close together"""
        clusters = []
        window = self.config.correlation_window_seconds
        
        sorted_cmds = sorted(commands, key=lambda x: x.started_at)
        current_cluster = []
        
        for i, cmd in enumerate(sorted_cmds):
            if not current_cluster:
                current_cluster.append(cmd)
                continue
            
            last_cmd = current_cluster[-1]
            try:
                last_time = datetime.fromisoformat(last_cmd.started_at)
                curr_time = datetime.fromisoformat(cmd.started_at)
                delta = (curr_time - last_time).total_seconds()
                
                if delta <= window:
                    current_cluster.append(cmd)
                else:
                    if len(current_cluster) > 1:
                        cluster = CorrelationCluster(
                            cluster_id=f"cluster_temporal_{uuid.uuid4().hex[:8]}",
                            command_ids=[c.command_id for c in current_cluster],
                            target=current_cluster[0].target,
                            tool_chain=[c.tool for c in current_cluster],
                            created_at=datetime.now().isoformat(),
                            correlation_type="temporal",
                            score=self._calculate_correlation_score(current_cluster)
                        )
                        clusters.append(cluster)
                    current_cluster = [cmd]
            except Exception:
                continue
        
        return clusters

    def _calculate_correlation_score(self, commands: List[CommandRecord]) -> float:
        """Calculate correlation score for a group of commands"""
        if not commands:
            return 0.0
        
        score = 0.0
        
        # More commands = higher correlation
        score += min(len(commands) * 0.1, 0.5)
        
        # Same target = higher correlation
        targets = set(c.target for c in commands if c.target)
        if len(targets) == 1:
            score += 0.3
        
        # Successful commands = higher correlation
        successful = sum(1 for c in commands if c.status == CommandStatus.COMPLETED)
        score += (successful / len(commands)) * 0.2
        
        return min(score, 1.0)

    def get_related_commands(self, command_id: str) -> List[str]:
        """Get commands related to a given command"""
        related = set()
        
        with self._lock:
            for cluster in self.clusters.values():
                if command_id in cluster.command_ids:
                    related.update(cluster.command_ids)
        
        related.discard(command_id)
        return list(related)


# ============================================================================
# BACKGROUND TASK MONITOR
# ============================================================================

class BackgroundTaskMonitor:
    """Monitors background/long-running tasks"""

    def __init__(self, config: AwarenessConfig = DEFAULT_AWARENESS_CONFIG):
        self.config = config
        self.tasks: Dict[str, BackgroundTask] = {}
        self._lock = threading.Lock()
        self._running = False
        self._monitor_thread: Optional[threading.Thread] = None
        self._completion_callbacks: List[Callable[[BackgroundTask], None]] = []

    def add_task(self, task: BackgroundTask) -> str:
        """Add a background task for monitoring"""
        with self._lock:
            self.tasks[task.task_id] = task
            logger.info(f"🔄 Background task registered: {task.task_id} (PID: {task.pid})")
        return task.task_id

    def register_completion_callback(self, callback: Callable[[BackgroundTask], None]):
        """Register callback to be called when a task completes"""
        self._completion_callbacks.append(callback)

    def start_monitoring(self):
        """Start the background monitoring thread"""
        if self._running:
            return
        
        self._running = True
        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()
        logger.info("🔍 Background task monitor started")

    def stop_monitoring(self):
        """Stop the background monitoring thread"""
        self._running = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=5)
        logger.info("🛑 Background task monitor stopped")

    def _monitor_loop(self):
        """Main monitoring loop"""
        while self._running:
            try:
                completed_tasks = []
                
                with self._lock:
                    for task_id, task in list(self.tasks.items()):
                        try:
                            # Check if process is still running
                            process = psutil.Process(task.pid)
                            if process.status() == psutil.STATUS_ZOMBIE:
                                completed_tasks.append(task_id)
                            else:
                                # Update task status
                                task.last_check = datetime.now().isoformat()
                                task.check_count += 1
                                
                                # Try to read any available output
                                # This would need actual file handles in production
                                
                        except psutil.NoSuchProcess:
                            # Process has completed
                            completed_tasks.append(task_id)
                        except psutil.AccessDenied:
                            # Can't access process, assume it might be done
                            task.last_check = datetime.now().isoformat()
                
                # Handle completed tasks
                for task_id in completed_tasks:
                    self._handle_completion(task_id)
                
                time.sleep(self.config.background_check_interval)
                
            except Exception as e:
                logger.error(f"Error in background monitor: {e}")
                time.sleep(5)

    def _handle_completion(self, task_id: str):
        """Handle task completion"""
        with self._lock:
            if task_id not in self.tasks:
                return
            
            task = self.tasks[task_id]
            task.status = CommandStatus.COMPLETED
            task.analysis_pending = True
            
            logger.info(f"✅ Background task completed: {task_id}")
        
        # Call completion callbacks
        for callback in self._completion_callbacks:
            try:
                callback(task)
            except Exception as e:
                logger.error(f"Completion callback error: {e}")

    def get_task(self, task_id: str) -> Optional[BackgroundTask]:
        """Get a background task by ID"""
        with self._lock:
            return self.tasks.get(task_id)

    def get_all_tasks(self) -> List[BackgroundTask]:
        """Get all background tasks"""
        with self._lock:
            return list(self.tasks.values())

    def get_pending_tasks(self) -> List[BackgroundTask]:
        """Get tasks that need analysis"""
        with self._lock:
            return [t for t in self.tasks.values() if t.analysis_pending]


# ============================================================================
# COMMAND AWARENESS ENGINE (MAIN CLASS)
# ============================================================================

class CommandAwarenessEngine:
    """
    Main awareness engine that tracks all commands, monitors background tasks,
    correlates results, and manages intelligent backtracking.
    """

    def __init__(self, config: AwarenessConfig = DEFAULT_AWARENESS_CONFIG):
        self.config = config
        self.base_dir = Path(config.base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        
        # Command history
        self._command_history: Dict[str, CommandRecord] = {}
        self._command_order: deque = deque(maxlen=config.max_command_history)
        self._lock = threading.RLock()
        
        # Sub-engines
        self.result_analyzer = ResultAnalyzer()
        self.backtrack_engine = BacktrackEngine(config)
        self.correlation_engine = CorrelationEngine(config)
        self.background_monitor = BackgroundTaskMonitor(config)
        
        # Current context
        self._current_session_id: Optional[str] = None
        self._current_target: Optional[str] = None
        self._active_tool_chain: List[str] = []
        
        # Statistics
        self._stats = {
            "total_commands": 0,
            "successful_commands": 0,
            "failed_commands": 0,
            "background_tasks": 0,
            "backtracks_triggered": 0,
            "insights_generated": 0
        }
        
        # Register completion callback
        self.background_monitor.register_completion_callback(self._on_background_task_complete)
        
        # Load persisted state if exists
        self._load_state()
        
        logger.info(f"🧠 Command Awareness Engine initialized (config: {config.base_dir})")

    def start(self):
        """Start all monitoring systems"""
        self.background_monitor.start_monitoring()
        logger.info("🚀 Command Awareness Engine started")

    def stop(self):
        """Stop all monitoring systems and persist state"""
        self.background_monitor.stop_monitoring()
        if self.config.persist_on_shutdown:
            self._save_state()
        logger.info("🛑 Command Awareness Engine stopped")

    # =========================================================================
    # COMMAND TRACKING
    # =========================================================================

    def record_command_start(
        self,
        command: str,
        tool: str,
        target: Optional[str] = None,
        pid: Optional[int] = None,
        is_background: bool = False,
        parent_task_id: Optional[str] = None,
        tags: List[str] = None,
        metadata: Dict[str, Any] = None
    ) -> str:
        """Record the start of a command execution"""
        command_id = f"cmd_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:8]}"
        
        record = CommandRecord(
            command_id=command_id,
            command=command,
            tool=tool,
            target=target or self._current_target,
            status=CommandStatus.BACKGROUND if is_background else CommandStatus.RUNNING,
            started_at=datetime.now().isoformat(),
            pid=pid,
            parent_task_id=parent_task_id,
            tags=tags or [],
            metadata=metadata or {}
        )
        
        with self._lock:
            self._command_history[command_id] = record
            self._command_order.append(command_id)
            self._active_tool_chain.append(tool)
            self._stats["total_commands"] += 1
            
            if is_background and pid:
                self._stats["background_tasks"] += 1
                # Register as background task
                bg_task = BackgroundTask(
                    task_id=f"bg_{command_id}",
                    command_id=command_id,
                    command=command,
                    tool=tool,
                    target=target,
                    started_at=record.started_at,
                    pid=pid,
                    metadata=metadata or {}
                )
                self.background_monitor.add_task(bg_task)
        
        logger.info(f"📝 Command recorded: {command_id} [{tool}] {'(background)' if is_background else ''}")
        return command_id

    def record_command_complete(
        self,
        command_id: str,
        return_code: int,
        stdout: str = "",
        stderr: str = "",
        execution_time: Optional[float] = None
    ) -> CommandRecord:
        """Record the completion of a command"""
        with self._lock:
            if command_id not in self._command_history:
                raise ValueError(f"Unknown command ID: {command_id}")
            
            record = self._command_history[command_id]
            record.completed_at = datetime.now().isoformat()
            record.return_code = return_code
            record.execution_time = execution_time
            record.stdout_summary = stdout[:5000] if stdout else ""
            record.stderr_summary = stderr[:2000] if stderr else ""
            record.result_hash = hashlib.md5((stdout + stderr).encode()).hexdigest()
            
            # Determine status
            # Exit 0 = success, Exit 1 = normal for grep/diff (no match/differ)
            # Exit >= 2 = actual failure
            if return_code == 0:
                record.status = CommandStatus.COMPLETED
                self._stats["successful_commands"] += 1
            elif return_code == 1 and record.tool in (
                'grep', 'diff', 'cmp', 'test', 'find', 'awk', 'sed',
                'nikto', 'wc', 'head', 'tail', 'cut', 'sort', 'uniq',
            ):
                record.status = CommandStatus.COMPLETED
                self._stats["successful_commands"] += 1
            else:
                record.status = CommandStatus.FAILED
                self._stats["failed_commands"] += 1
        
        # Analyze results
        if self.config.result_analysis_enabled:
            insights = self.result_analyzer.analyze(record)
            record.insights = insights[:self.config.max_insights_per_task]
            self._stats["insights_generated"] += len(record.insights)
        
        # Check for backtracking
        if self.config.auto_backtrack_enabled:
            should_backtrack, reason = self.backtrack_engine.should_backtrack(record)
            if should_backtrack:
                record.needs_backtrack = True
                record.backtrack_reason = reason
                self.backtrack_engine.create_backtrack_action(record, reason)
                self._stats["backtracks_triggered"] += 1
        
        # Update correlations
        recent_commands = self.get_recent_commands(50)
        self.correlation_engine.correlate(recent_commands)
        
        logger.info(f"✅ Command completed: {command_id} (code: {return_code})")
        return record

    def record_command_timeout(self, command_id: str, partial_stdout: str = "", partial_stderr: str = ""):
        """Record a command timeout"""
        with self._lock:
            if command_id not in self._command_history:
                return
            
            record = self._command_history[command_id]
            record.status = CommandStatus.TIMEOUT
            record.completed_at = datetime.now().isoformat()
            record.stdout_summary = partial_stdout[:5000]
            record.stderr_summary = partial_stderr[:2000]
            record.needs_backtrack = True
            record.backtrack_reason = "timeout"
            self._stats["failed_commands"] += 1
        
        # Create backtrack action
        self.backtrack_engine.create_backtrack_action(record, "timeout")
        self._stats["backtracks_triggered"] += 1
        
        logger.warning(f"⏰ Command timeout: {command_id}")

    # =========================================================================
    # QUERY METHODS
    # =========================================================================

    def get_command(self, command_id: str) -> Optional[CommandRecord]:
        """Get a command record by ID"""
        with self._lock:
            return self._command_history.get(command_id)

    def get_recent_commands(self, count: int = 20) -> List[CommandRecord]:
        """Get recent commands in order"""
        with self._lock:
            recent_ids = list(self._command_order)[-count:]
            return [self._command_history[cid] for cid in recent_ids if cid in self._command_history]

    def get_commands_by_tool(self, tool: str) -> List[CommandRecord]:
        """Get all commands for a specific tool"""
        with self._lock:
            return [r for r in self._command_history.values() if r.tool.lower() == tool.lower()]

    def get_commands_by_target(self, target: str) -> List[CommandRecord]:
        """Get all commands for a specific target"""
        with self._lock:
            return [r for r in self._command_history.values() if r.target == target]

    def get_commands_by_status(self, status: CommandStatus) -> List[CommandRecord]:
        """Get all commands with a specific status"""
        with self._lock:
            return [r for r in self._command_history.values() if r.status == status]

    def get_failed_commands(self) -> List[CommandRecord]:
        """Get all failed commands"""
        return self.get_commands_by_status(CommandStatus.FAILED)

    def get_commands_needing_backtrack(self) -> List[CommandRecord]:
        """Get commands that need backtracking"""
        with self._lock:
            return [r for r in self._command_history.values() if r.needs_backtrack]

    def search_commands(self, query: str) -> List[CommandRecord]:
        """Search commands by content"""
        query_lower = query.lower()
        with self._lock:
            results = []
            for record in self._command_history.values():
                if (query_lower in record.command.lower() or
                    query_lower in record.stdout_summary.lower() or
                    query_lower in record.tool.lower() or
                    (record.target and query_lower in record.target.lower())):
                    results.append(record)
            return results

    # =========================================================================
    # CONTEXT MANAGEMENT
    # =========================================================================

    def set_context(self, session_id: Optional[str] = None, target: Optional[str] = None):
        """Set current context"""
        with self._lock:
            if session_id:
                self._current_session_id = session_id
            if target:
                self._current_target = target
        logger.info(f"🎯 Context updated: session={session_id}, target={target}")

    def get_context(self) -> Dict[str, Any]:
        """Get current context"""
        with self._lock:
            return {
                "session_id": self._current_session_id,
                "target": self._current_target,
                "active_tool_chain": list(self._active_tool_chain[-10:]),
                "total_commands": self._stats["total_commands"],
                "background_tasks": len(self.background_monitor.get_all_tasks())
            }

    def get_full_awareness(self) -> Dict[str, Any]:
        """Get complete awareness state for AI context"""
        with self._lock:
            recent = self.get_recent_commands(20)
            pending_backtracks = self.backtrack_engine.get_pending_backtracks()
            background_tasks = self.background_monitor.get_all_tasks()
            failed = self.get_failed_commands()[-5:]
            
            return {
                "context": self.get_context(),
                "statistics": self._stats.copy(),
                "recent_commands": [
                    {
                        "id": r.command_id,
                        "tool": r.tool,
                        "target": r.target,
                        "status": r.status.value,
                        "execution_time": r.execution_time,
                        "insights": r.insights[:3]
                    }
                    for r in recent
                ],
                "background_tasks": [
                    {
                        "id": t.task_id,
                        "tool": t.tool,
                        "target": t.target,
                        "status": t.status.value,
                        "check_count": t.check_count,
                        "progress": t.progress_percent
                    }
                    for t in background_tasks
                ],
                "pending_backtracks": [
                    {
                        "id": b.action_id,
                        "reason": b.reason,
                        "priority": b.priority.value
                    }
                    for b in pending_backtracks
                ],
                "recent_failures": [
                    {
                        "id": f.command_id,
                        "tool": f.tool,
                        "reason": f.backtrack_reason
                    }
                    for f in failed
                ],
                "tool_chain": list(self._active_tool_chain[-10:])
            }

    # =========================================================================
    # BACKGROUND TASK HANDLING
    # =========================================================================

    def _on_background_task_complete(self, task: BackgroundTask):
        """Called when a background task completes"""
        logger.info(f"🔔 Background task completed: {task.task_id}")
        
        # Find corresponding command record
        with self._lock:
            if task.command_id in self._command_history:
                record = self._command_history[task.command_id]
                
                # Update with collected output
                record.stdout_summary = task.stdout_buffer[:5000]
                record.stderr_summary = task.stderr_buffer[:2000]
                record.status = CommandStatus.COMPLETED
                record.completed_at = datetime.now().isoformat()
                
                # Analyze results
                if self.config.result_analysis_enabled:
                    insights = self.result_analyzer.analyze(record)
                    record.insights = insights
                    self._stats["insights_generated"] += len(insights)
                    
                    logger.info(f"📊 Generated {len(insights)} insights from background task")
                    for insight in insights[:5]:
                        logger.info(f"   💡 {insight}")
                
                # Check for follow-up suggestions
                suggestions = self.result_analyzer.suggest_follow_up(record)
                if suggestions:
                    logger.info(f"💭 Follow-up suggestions for {task.tool}:")
                    for s in suggestions[:3]:
                        logger.info(f"   → {s['tool']}: {s['reason']}")
                
                # Check if backtracking needed
                should_backtrack, reason = self.backtrack_engine.should_backtrack(record)
                if should_backtrack:
                    record.needs_backtrack = True
                    record.backtrack_reason = reason
                    logger.warning(f"⚠️ Backtrack needed: {reason}")

    def wait_for_background_task(self, task_id: str, timeout: Optional[int] = None) -> Optional[BackgroundTask]:
        """Wait for a specific background task to complete"""
        start_time = time.time()
        
        while True:
            task = self.background_monitor.get_task(task_id)
            if not task:
                return None
            
            if task.status == CommandStatus.COMPLETED:
                return task
            
            if timeout and (time.time() - start_time) > timeout:
                logger.warning(f"⏰ Timeout waiting for background task: {task_id}")
                return task
            
            time.sleep(self.config.background_check_interval)

    # =========================================================================
    # PERSISTENCE
    # =========================================================================

    def _save_state(self):
        """Save current state to disk"""
        state_file = self.base_dir / "awareness_state.json"
        
        with self._lock:
            state = {
                "saved_at": datetime.now().isoformat(),
                "session_id": self._current_session_id,
                "target": self._current_target,
                "stats": self._stats,
                "command_history": {
                    cid: record.to_dict()
                    for cid, record in list(self._command_history.items())[-1000:]
                },
                "command_order": list(self._command_order)[-1000:],
                "backtrack_history": [b.to_dict() for b in self.backtrack_engine.backtrack_history[-100:]],
                "correlation_clusters": {
                    cid: cluster.to_dict()
                    for cid, cluster in self.correlation_engine.clusters.items()
                }
            }
        
        with open(state_file, 'w') as f:
            json.dump(state, f, indent=2)
        
        logger.info(f"💾 Awareness state saved to {state_file}")

    def _load_state(self):
        """Load state from disk if exists"""
        state_file = self.base_dir / "awareness_state.json"
        
        if not state_file.exists():
            return
        
        try:
            with open(state_file, 'r') as f:
                state = json.load(f)
            
            with self._lock:
                self._current_session_id = state.get("session_id")
                self._current_target = state.get("target")
                self._stats.update(state.get("stats", {}))
                
                # Restore command history
                for cid, data in state.get("command_history", {}).items():
                    self._command_history[cid] = CommandRecord.from_dict(data)
                
                self._command_order = deque(
                    state.get("command_order", []),
                    maxlen=self.config.max_command_history
                )
            
            logger.info(f"📂 Awareness state loaded from {state_file}")
            
        except Exception as e:
            logger.error(f"Failed to load awareness state: {e}")

    # =========================================================================
    # STATISTICS AND REPORTING
    # =========================================================================

    def get_statistics(self) -> Dict[str, Any]:
        """Get awareness engine statistics"""
        with self._lock:
            return {
                **self._stats,
                "command_history_size": len(self._command_history),
                "active_background_tasks": len(self.background_monitor.get_all_tasks()),
                "pending_backtracks": len(self.backtrack_engine.get_pending_backtracks()),
                "correlation_clusters": len(self.correlation_engine.clusters)
            }

    def generate_report(self) -> str:
        """Generate a human-readable awareness report"""
        stats = self.get_statistics()
        context = self.get_context()
        recent = self.get_recent_commands(10)
        
        report = f"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                    🧠 COMMAND AWARENESS REPORT                                ║
╠══════════════════════════════════════════════════════════════════════════════╣
║ Session: {context['session_id'] or 'N/A':<66} ║
║ Target:  {context['target'] or 'N/A':<66} ║
╠══════════════════════════════════════════════════════════════════════════════╣
║ STATISTICS                                                                    ║
╠──────────────────────────────────────────────────────────────────────────────╣
║ Total Commands:     {stats['total_commands']:<54} ║
║ Successful:         {stats['successful_commands']:<54} ║
║ Failed:             {stats['failed_commands']:<54} ║
║ Background Tasks:   {stats['active_background_tasks']:<54} ║
║ Insights Generated: {stats['insights_generated']:<54} ║
║ Backtracks:         {stats['backtracks_triggered']:<54} ║
╠══════════════════════════════════════════════════════════════════════════════╣
║ RECENT COMMANDS                                                               ║
╠──────────────────────────────────────────────────────────────────────────────╣
"""
        for cmd in recent:
            status_icon = "✅" if cmd.status == CommandStatus.COMPLETED else "❌"
            report += f"║ {status_icon} [{cmd.tool:<12}] {cmd.command:<50}   ║\n"
        
        report += """╚══════════════════════════════════════════════════════════════════════════════╝
"""
        return report


# ============================================================================
# GLOBAL INSTANCE
# ============================================================================

_global_awareness_engine: Optional[CommandAwarenessEngine] = None


def get_awareness_engine(config: AwarenessConfig = None) -> CommandAwarenessEngine:
    """Get or create global awareness engine"""
    global _global_awareness_engine
    if _global_awareness_engine is None:
        _global_awareness_engine = CommandAwarenessEngine(config or DEFAULT_AWARENESS_CONFIG)
    return _global_awareness_engine


def init_awareness_engine(config: AwarenessConfig = None) -> CommandAwarenessEngine:
    """Initialize global awareness engine with custom config"""
    global _global_awareness_engine
    _global_awareness_engine = CommandAwarenessEngine(config or DEFAULT_AWARENESS_CONFIG)
    return _global_awareness_engine


# ============================================================================
# CONVENIENCE FUNCTIONS
# ============================================================================

def track_command(command: str, tool: str, **kwargs) -> str:
    """Convenience function to track a command start"""
    return get_awareness_engine().record_command_start(command, tool, **kwargs)


def complete_command(command_id: str, return_code: int, **kwargs) -> CommandRecord:
    """Convenience function to record command completion"""
    return get_awareness_engine().record_command_complete(command_id, return_code, **kwargs)


def get_awareness() -> Dict[str, Any]:
    """Convenience function to get full awareness state"""
    return get_awareness_engine().get_full_awareness()


# ============================================================================
# TEST / DEMO
# ============================================================================

if __name__ == "__main__":
    print("🧠 Kraken AI Command Awareness Engine - Demo")
    print("=" * 60)
    
    # Initialize engine
    engine = get_awareness_engine()
    engine.start()
    
    # Set context
    engine.set_context(session_id="demo_session", target="example.com")
    
    # Simulate some commands
    cmd1 = engine.record_command_start("nmap -sV example.com", "nmap", target="example.com")
    time.sleep(0.5)
    engine.record_command_complete(
        cmd1, 0,
        stdout="22/tcp open ssh\n80/tcp open http\n443/tcp open https",
        execution_time=5.2
    )
    
    cmd2 = engine.record_command_start("gobuster dir -u http://example.com", "gobuster", target="example.com")
    time.sleep(0.5)
    engine.record_command_complete(
        cmd2, 0,
        stdout="/admin (Status: 301)\n/api (Status: 200)",
        execution_time=30.5
    )
    
    cmd3 = engine.record_command_start("sqlmap -u http://example.com/api?id=1", "sqlmap", target="example.com")
    time.sleep(0.5)
    engine.record_command_complete(
        cmd3, 1,
        stderr="Connection timeout after 30 seconds",
        execution_time=30.0
    )
    
    # Get awareness
    awareness = engine.get_full_awareness()
    print("\n📊 Awareness State:")
    print(json.dumps(awareness, indent=2))
    
    # Generate report
    print("\n" + engine.generate_report())
    
    # Check for backtracks
    backtracks = engine.backtrack_engine.get_pending_backtracks()
    print(f"\n⚠️ Pending Backtracks: {len(backtracks)}")
    for bt in backtracks:
        print(f"   - {bt.reason}: {bt.new_command}")
    
    engine.stop()
    print("\n✅ Demo completed!")


# Alias for backward compatibility
AwarenessEngine = CommandAwarenessEngine

# Export all classes
__all__ = [
    'CommandStatus',
    'TaskPriority', 
    'DependencyType',
    'AwarenessConfig',
    'CommandRecord',
    'BackgroundTask',
    'CorrelationCluster',
    'BacktrackAction',
    'ResultAnalyzer',
    'BacktrackEngine',
    'CorrelationEngine',
    'BackgroundTaskMonitor',
    'CommandAwarenessEngine',
    'AwarenessEngine',  # Alias
]
