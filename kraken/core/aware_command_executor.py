#!/usr/bin/env python3
"""
Kraken AI Awareness-Enabled Command Executor - v4.6.1

Enhanced command executor that integrates with the Command Awareness Engine.
All commands are automatically tracked, analyzed, and correlated.

Features:
- Automatic command tracking with awareness engine
- Background task registration and monitoring
- Result analysis and insight generation
- Automatic backtracking for failed commands
- Full command history correlation

Author: Kraken AI Team
Version: 4.6.1.0
"""

import logging
import subprocess
import time
import threading
import traceback
import os
import re
from typing import Dict, Any, Optional, Callable
from datetime import datetime

from core.visual import ModernVisualEngine
from core.telemetry import TelemetryCollector
from core.awareness_engine import (
    get_awareness_engine,
    CommandAwarenessEngine,
    CommandStatus,
    AwarenessConfig
)

logger = logging.getLogger(__name__)

# Light blue separator bar between command execution blocks
_LB = "\033[38;5;117m"  # Light blue (sky blue)
_RST = "\033[0m"
_SEP_BAR = f"{_LB}{'━' * 79}{_RST}"

# Default timeout
DEFAULT_TIMEOUT = 300
BACKGROUND_THRESHOLD = 120  # Commands expected to take > 2 minutes run in background


class AwareProcessManager:
    """Process manager with awareness engine integration"""
    
    _active_processes: Dict[int, Dict[str, Any]] = {}
    _process_lock = threading.Lock()
    
    @classmethod
    def register_process(cls, pid: int, command: str, command_id: str, process_obj, is_background: bool = False):
        """Register a new active process with awareness tracking"""
        with cls._process_lock:
            cls._active_processes[pid] = {
                "pid": pid,
                "command": command,
                "command_id": command_id,
                "process": process_obj,
                "start_time": time.time(),
                "status": "running",
                "is_background": is_background,
                "progress": 0.0,
                "last_output": "",
                "bytes_processed": 0
            }
            logger.info(f"🆔 REGISTERED: Process {pid} - {command}")
    
    @classmethod
    def update_progress(cls, pid: int, progress: float, last_output: str = "", bytes_processed: int = 0):
        """Update process progress"""
        with cls._process_lock:
            if pid in cls._active_processes:
                info = cls._active_processes[pid]
                info["progress"] = progress
                info["last_output"] = last_output
                info["bytes_processed"] = bytes_processed
                runtime = time.time() - info["start_time"]
                info["runtime"] = runtime
                if progress > 0:
                    info["eta"] = (runtime / progress) * (1.0 - progress)
    
    @classmethod
    def cleanup_process(cls, pid: int) -> Optional[Dict[str, Any]]:
        """Remove process from registry"""
        with cls._process_lock:
            if pid in cls._active_processes:
                info = cls._active_processes.pop(pid)
                logger.info(f"🧹 CLEANUP: Process {pid} removed from registry")
                return info
        return None
    
    @classmethod
    def get_process_info(cls, pid: int) -> Optional[Dict[str, Any]]:
        """Get process information"""
        with cls._process_lock:
            return cls._active_processes.get(pid)
    
    @classmethod
    def get_all_processes(cls) -> Dict[int, Dict[str, Any]]:
        """Get all registered processes"""
        with cls._process_lock:
            return dict(cls._active_processes)


class AwareCommandExecutor:
    """
    Command executor with full awareness engine integration.
    Tracks all commands, monitors background tasks, and analyzes results.
    """
    
    # Tools known to be long-running
    BACKGROUND_TOOLS = {
        "sqlmap": 180,  # SQLMap can take 3+ minutes
        "nikto": 300,   # Nikto full scan takes time
        "wpscan": 180,  # WordPress scans are thorough
        "nuclei": 300,  # Large template scans take time
        "amass": 600,   # DNS enumeration is slow
        "masscan": 120, # Fast but large ranges take time
        "feroxbuster": 300,  # Recursive scanning
    }
    
    def __init__(
        self,
        command: str,
        timeout: int = DEFAULT_TIMEOUT,
        tool: Optional[str] = None,
        target: Optional[str] = None,
        force_background: bool = False,
        awareness_engine: Optional[CommandAwarenessEngine] = None
    ):
        self.command = command
        self.timeout = timeout
        self.tool = tool or self._detect_tool(command)
        self.target = target or self._detect_target(command)
        self.force_background = force_background
        self.awareness_engine = awareness_engine or get_awareness_engine()
        
        self.process = None
        self.stdout_data = ""
        self.stderr_data = ""
        self.stdout_thread = None
        self.stderr_thread = None
        self.return_code = None
        self.timed_out = False
        self.start_time = None
        self.end_time = None
        self.command_id = None
        self.telemetry = TelemetryCollector()
        
        # Determine if this should be a background task
        expected_duration = self.BACKGROUND_TOOLS.get(self.tool.lower(), 60)
        self.is_background = force_background or (expected_duration > BACKGROUND_THRESHOLD)
    
    def _detect_tool(self, command: str) -> str:
        """Detect tool from command"""
        # List of known tools (security + common utilities)
        known_tools = [
            "nmap", "sqlmap", "nuclei", "gobuster", "nikto", "ffuf",
            "feroxbuster", "httpx", "subfinder", "amass", "masscan",
            "hydra", "john", "hashcat", "wpscan", "dirsearch", "katana",
            "gau", "waybackurls", "arjun", "dalfox", "netexec", "enum4linux",
            "smbmap", "rpcclient", "prowler", "trivy", "checkov", "ghidra",
            "radare2", "binwalk", "strings", "exiftool", "curl", "wget",
            "python3", "python", "ruby", "perl", "grep", "find", "awk",
            "sed", "objdump", "readelf", "file", "checksec", "gdb",
            "r2", "rabin2", "rustscan", "autorecon", "responder",
            "msfconsole", "msfvenom", "searchsploit", "volatility",
            "foremost", "autopsy", "tcpdump", "tshark", "wireshark",
            "aircrack-ng", "wfuzz", "ropper", "ropgadget", "pwntools",
            "arp-scan", "nbtscan", "docker", "kubectl", "terraform"
        ]

        # Strip shell wrappers: cd /path && ..., bash -c '...', etc.
        _cmd = command.strip()
        skip_prefixes = ("cd ", "bash -c", "sh -c", "sudo ")
        while True:
            changed = False
            for prefix in skip_prefixes:
                if _cmd.startswith(prefix):
                    # For 'cd ... && rest', skip to 'rest'
                    if '&&' in _cmd:
                        _cmd = _cmd.split('&&', 1)[1].strip()
                        changed = True
                    elif ';' in _cmd:
                        _cmd = _cmd.split(';', 1)[1].strip()
                        changed = True
                    else:
                        break
            if not changed:
                break

        # Check known tools in the cleaned command
        cmd_lower = _cmd.lower()
        for tool in known_tools:
            if tool in cmd_lower:
                return tool

        # Try to extract first meaningful word from cleaned command
        parts = _cmd.strip().split()
        if parts:
            first_word = parts[0].split('/')[-1]  # Handle full paths
            if first_word not in ('cd', 'bash', 'sh', '#', 'echo', 'export'):
                return first_word

        # Fallback: try original command known tools check
        orig_lower = command.lower()
        for tool in known_tools:
            if tool in orig_lower:
                return tool

        parts = command.strip().split()
        if parts:
            return parts[0].split('/')[-1]

        return "unknown"
    
    def _detect_target(self, command: str) -> Optional[str]:
        """Detect target from command"""
        # URL pattern
        url_pattern = r'https?://[^\s]+'
        url_match = re.search(url_pattern, command)
        if url_match:
            return url_match.group(0)
        
        # IP address pattern
        ip_pattern = r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}(?:/\d{1,2})?\b'
        ip_match = re.search(ip_pattern, command)
        if ip_match:
            return ip_match.group(0)
        
        # Domain pattern (simple)
        domain_pattern = r'\b(?:[a-zA-Z0-9][-a-zA-Z0-9]*\.)+[a-zA-Z]{2,}\b'
        domain_match = re.search(domain_pattern, command)
        if domain_match:
            return domain_match.group(0)
        
        return None
    
    def _read_stdout(self):
        """Thread function to read stdout"""
        try:
            for line in iter(self.process.stdout.readline, ''):
                if line:
                    self.stdout_data += line
                    logger.debug(f"📤 STDOUT: {line.strip()}")
        except Exception as e:
            logger.error(f"Error reading stdout: {e}")
    
    def _read_stderr(self):
        """Thread function to read stderr"""
        try:
            for line in iter(self.process.stderr.readline, ''):
                if line:
                    self.stderr_data += line
                    logger.debug(f"📥 STDERR: {line.strip()}")
        except Exception as e:
            logger.error(f"Error reading stderr: {e}")
    
    def _show_progress(self):
        """Show enhanced visual progress bar using ModernVisualEngine for consistency"""
        progress_chars = ModernVisualEngine.PROGRESS_STYLES['dots']
        start = time.time()
        i = 0
        last_log = 0

        while self.process and self.process.poll() is None:
            elapsed = time.time() - start
            char = progress_chars[i % len(progress_chars)]

            progress_percent = min((elapsed / self.timeout) * 100, 99.9)
            progress_fraction = progress_percent / 100

            bytes_processed = len(self.stdout_data) + len(self.stderr_data)
            speed = f"{bytes_processed/elapsed:.0f} B/s" if elapsed > 0 else "0 B/s"

            # Update process manager
            AwareProcessManager.update_progress(
                self.process.pid,
                progress_fraction,
                f"Running for {elapsed:.1f}s",
                bytes_processed
            )

            # ETA calculation
            eta = ""
            if progress_percent > 5:
                eta_secs = ((elapsed / progress_percent) * 100) - elapsed
                if eta_secs < 60:
                    eta = f"{eta_secs:.0f}s"
                else:
                    eta = f"{eta_secs/60:.1f}m"

            # Use ModernVisualEngine for consistent progress bar rendering
            progress_bar = ModernVisualEngine.render_progress_bar(
                progress_fraction,
                width=30,
                style='blocks',
                label=f"⚡ PROGRESS {char}",
                eta=eta,
                speed=speed
            )

            # Log every ~10 seconds at INFO level
            if elapsed - last_log >= 10 or elapsed < 1:
                logger.info(f"{progress_bar} | {self.tool}")
                last_log = elapsed

            time.sleep(0.8)
            i += 1

            if elapsed > self.timeout:
                break
    
    def execute(self) -> Dict[str, Any]:
        """Execute the command with awareness tracking"""
        self.start_time = time.time()
        
        # Record command start with awareness engine
        self.command_id = self.awareness_engine.record_command_start(
            command=self.command,
            tool=self.tool,
            target=self.target,
            is_background=self.is_background,
            metadata={
                "timeout": self.timeout,
                "expected_background": self.is_background
            }
        )
        
        logger.info(_SEP_BAR)
        logger.info(f"🚀 EXECUTING: {self.command}")
        logger.info(f"🔧 TOOL: {self.tool} | 🎯 TARGET: {self.target or 'N/A'} | "
                   f"⏱️ TIMEOUT: {self.timeout}s | 🔄 BACKGROUND: {self.is_background}")
        logger.info(f"🆔 COMMAND ID: {self.command_id}")
        
        try:
            self.process = subprocess.Popen(
                self.command,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                stdin=subprocess.DEVNULL,  # Prevent stdin blocking
                text=True,
                bufsize=1
            )
            
            pid = self.process.pid
            logger.info(f"🆔 PROCESS: PID {pid} started")
            
            # Register with process manager
            AwareProcessManager.register_process(
                pid, self.command, self.command_id, self.process, self.is_background
            )
            
            # Update awareness engine with PID
            if self.command_id in self.awareness_engine._command_history:
                self.awareness_engine._command_history[self.command_id].pid = pid
            
            # Start output reader threads
            self.stdout_thread = threading.Thread(target=self._read_stdout, daemon=True)
            self.stderr_thread = threading.Thread(target=self._read_stderr, daemon=True)
            self.stdout_thread.start()
            self.stderr_thread.start()
            
            # Start progress tracker
            progress_thread = threading.Thread(target=self._show_progress, daemon=True)
            progress_thread.start()
            
            # Wait for completion
            try:
                self.return_code = self.process.wait(timeout=self.timeout)
                self.end_time = time.time()
                
                # Join reader threads
                self.stdout_thread.join(timeout=1)
                self.stderr_thread.join(timeout=1)
                
                execution_time = self.end_time - self.start_time
                
                # Cleanup process registry
                AwareProcessManager.cleanup_process(pid)
                
                # Record completion with awareness engine
                record = self.awareness_engine.record_command_complete(
                    self.command_id,
                    self.return_code,
                    stdout=self.stdout_data,
                    stderr=self.stderr_data,
                    execution_time=execution_time
                )
                
                # Log insights
                if record.insights:
                    logger.info(f"💡 INSIGHTS ({len(record.insights)}):")
                    for insight in record.insights[:5]:
                        logger.info(f"   • {insight}")
                
                # Check for backtrack
                if record.needs_backtrack:
                    logger.warning(f"⚠️ BACKTRACK NEEDED: {record.backtrack_reason}")
                
                success = self.return_code == 0
                self._log_results(success, execution_time)
                
                self.telemetry.record_execution(success, execution_time)
                
                return {
                    "command_id": self.command_id,
                    "stdout": self.stdout_data,
                    "stderr": self.stderr_data,
                    "return_code": self.return_code,
                    "success": success,
                    "timed_out": False,
                    "partial_results": False,
                    "execution_time": execution_time,
                    "timestamp": datetime.now().isoformat(),
                    "insights": record.insights,
                    "needs_backtrack": record.needs_backtrack
                }
                
            except subprocess.TimeoutExpired:
                self.end_time = time.time()
                execution_time = self.end_time - self.start_time
                
                self.timed_out = True
                logger.warning(f"⏰ TIMEOUT: Command timed out after {self.timeout}s")
                
                # Terminate process
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    logger.error(f"🔪 FORCE KILL: Process {pid} not responding")
                    self.process.kill()
                
                self.return_code = -1
                
                # Record timeout with awareness engine
                self.awareness_engine.record_command_timeout(
                    self.command_id,
                    partial_stdout=self.stdout_data,
                    partial_stderr=self.stderr_data
                )
                
                self.telemetry.record_execution(False, execution_time)
                
                # Check if we have partial results
                has_results = bool(self.stdout_data or self.stderr_data)
                
                return {
                    "command_id": self.command_id,
                    "stdout": self.stdout_data,
                    "stderr": self.stderr_data,
                    "return_code": -1,
                    "success": has_results,  # Partial success if we have data
                    "timed_out": True,
                    "partial_results": has_results,
                    "execution_time": execution_time,
                    "timestamp": datetime.now().isoformat(),
                    "insights": [],
                    "needs_backtrack": True
                }
                
        except Exception as e:
            self.end_time = time.time()
            execution_time = self.end_time - self.start_time if self.start_time else 0
            
            logger.error(f"💥 ERROR: Command execution failed: {e}")
            logger.error(f"🔍 TRACEBACK: {traceback.format_exc()}")
            
            # Record failure with awareness engine
            if self.command_id:
                self.awareness_engine.record_command_complete(
                    self.command_id,
                    return_code=-1,
                    stdout=self.stdout_data,
                    stderr=f"Error: {str(e)}\n{self.stderr_data}",
                    execution_time=execution_time
                )
            
            self.telemetry.record_execution(False, execution_time)
            
            return {
                "command_id": self.command_id,
                "stdout": self.stdout_data,
                "stderr": f"Error executing command: {str(e)}\n{self.stderr_data}",
                "return_code": -1,
                "success": False,
                "timed_out": False,
                "partial_results": bool(self.stdout_data or self.stderr_data),
                "execution_time": execution_time,
                "timestamp": datetime.now().isoformat(),
                "insights": [],
                "needs_backtrack": True
            }
    
    def _log_results(self, success: bool, execution_time: float):
        """Log formatted results with VoidSpectre theme colors"""
        status_icon = "✅" if success else "❌"
        status_text = "SUCCESS" if success else "FAILED"
        
        output_size = len(self.stdout_data) + len(self.stderr_data)
        
        # VoidSpectre color theme
        G = "\033[38;5;76m" if success else "\033[38;5;196m"  # Green/Red
        P = "\033[38;5;135m"   # Amethyst purple (borders)
        A = "\033[38;5;147m"   # Arctic lilac (labels)
        C = "\033[38;5;255m"   # Chalk white (values)
        D = "\033[2m"          # Dim
        R = "\033[0m"          # Reset
        
        # Speed calculation
        speed = f"{output_size/execution_time:.0f} B/s" if execution_time > 0 else "N/A"
        
        logger.info(
            f"\n{P}╭──────────────────────────────────────────────────────────────────────────────{R}\n"
            f"{P}│{R} {G}{status_icon} COMMAND RESULTS: {status_text}{R}\n"
            f"{P}├──────────────────────────────────────────────────────────────────────────────{R}\n"
            f"{P}│{R} {A}🆔 ID:{R}       {C}{self.command_id}{R}\n"
            f"{P}│{R} {A}🔧 Tool:{R}     {C}{self.tool}{R}\n"
            f"{P}│{R} {A}🎯 Target:{R}   {C}{self.target or 'N/A'}{R}\n"
            f"{P}│{R} {A}⏱️  Duration:{R} {C}{execution_time:.2f}s{R}  {D}({speed}){R}\n"
            f"{P}│{R} {A}📊 Output:{R}   {C}{output_size} bytes{R}\n"
            f"{P}│{R} {A}🔢 Exit:{R}     {G}{self.return_code}{R}\n"
            f"{P}╰──────────────────────────────────────────────────────────────────────────────{R}"
        )
        logger.info(_SEP_BAR)


def execute_with_awareness(
    command: str,
    timeout: int = DEFAULT_TIMEOUT,
    tool: Optional[str] = None,
    target: Optional[str] = None,
    force_background: bool = False
) -> Dict[str, Any]:
    """
    Convenience function to execute a command with awareness tracking.
    
    Args:
        command: Command to execute
        timeout: Timeout in seconds
        tool: Tool name (auto-detected if not provided)
        target: Target (auto-detected if not provided)
        force_background: Force background execution
        
    Returns:
        Execution result with awareness data
    """
    executor = AwareCommandExecutor(
        command=command,
        timeout=timeout,
        tool=tool,
        target=target,
        force_background=force_background
    )
    return executor.execute()


# ============================================================================
# INTEGRATION HELPERS
# ============================================================================

def wrap_existing_executor(original_execute_func: Callable) -> Callable:
    """
    Wrap an existing execute function to add awareness tracking.
    
    Args:
        original_execute_func: Original execution function
        
    Returns:
        Wrapped function with awareness tracking
    """
    def wrapped_execute(command: str, **kwargs) -> Dict[str, Any]:
        engine = get_awareness_engine()
        
        # Detect tool and target
        tool = kwargs.get('tool') or command.split()[0].split('/')[-1]
        target = kwargs.get('target')
        
        # Record start
        command_id = engine.record_command_start(
            command=command,
            tool=tool,
            target=target,
            metadata=kwargs
        )
        
        try:
            # Execute original function
            result = original_execute_func(command, **kwargs)
            
            # Record completion
            engine.record_command_complete(
                command_id,
                result.get('return_code', -1),
                stdout=result.get('stdout', ''),
                stderr=result.get('stderr', ''),
                execution_time=result.get('execution_time', 0)
            )
            
            # Add command_id to result
            result['command_id'] = command_id
            
            return result
            
        except Exception as e:
            # Record failure
            engine.record_command_complete(
                command_id,
                return_code=-1,
                stderr=str(e)
            )
            raise
    
    return wrapped_execute


# ============================================================================
# TEST
# ============================================================================

if __name__ == "__main__":
    print("🧠 Kraken AI Aware Command Executor - Demo")
    print("=" * 60)
    
    # Initialize awareness engine
    engine = get_awareness_engine()
    engine.start()
    engine.set_context(session_id="demo", target="example.com")
    
    # Test execution
    print("\n📋 Test 1: Simple command")
    result = execute_with_awareness("echo 'Hello World' && sleep 1")
    print(f"Result: {result['success']} | Command ID: {result['command_id']}")
    
    print("\n📋 Test 2: Command with target detection")
    result = execute_with_awareness("ping -c 2 8.8.8.8")
    print(f"Result: {result['success']} | Detected target: {result.get('target', 'N/A')}")
    
    print("\n📋 Test 3: Get awareness state")
    state = engine.get_full_awareness()
    print(f"Total commands: {state['statistics']['total_commands']}")
    print(f"Recent commands: {len(state['recent_commands'])}")
    
    print("\n📋 Test 4: Generate report")
    print(engine.generate_report())
    
    engine.stop()
    print("\n✅ Demo completed!")
