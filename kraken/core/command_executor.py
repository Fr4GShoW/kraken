"""
Enhanced Command Executor for Kraken AI

Enhanced command executor with caching, progress tracking, and better output handling.
Provides real-time stdout/stderr monitoring with visual progress indicators.
"""

import logging
import subprocess
import time
import threading
import traceback
from typing import Dict, Any
from datetime import datetime
from core.visual import ModernVisualEngine
from core.telemetry import TelemetryCollector

logger = logging.getLogger(__name__)

# Light blue separator bar between command execution blocks
_LB = "\033[38;5;117m"  # Light blue (sky blue)
_RST = "\033[0m"
_SEP_BAR = f"{_LB}{'━' * 79}{_RST}"

# Default command timeout (5 minutes)
COMMAND_TIMEOUT = 300


# NOTE: This is a local ProcessManager used by EnhancedCommandExecutor.
# A separate ProcessManager also exists in core/process_manager.py (used by kraken_server.py).
class ProcessManager:
    """Enhanced process manager for command termination and monitoring"""

    # Process tracking
    _active_processes = {}
    _process_lock = threading.Lock()

    @classmethod
    def register_process(cls, pid: int, command: str, process_obj):
        """Register a new active process"""
        with cls._process_lock:
            cls._active_processes[pid] = {
                "pid": pid,
                "command": command,
                "process": process_obj,
                "start_time": time.time(),
                "status": "running",
                "progress": 0.0,
                "last_output": "",
                "bytes_processed": 0
            }
            logger.info(f"🆔 REGISTERED: Process {pid} - {command}")

    @classmethod
    def update_process_progress(cls, pid: int, progress: float, last_output: str = "", bytes_processed: int = 0):
        """Update process progress and stats"""
        with cls._process_lock:
            if pid in cls._active_processes:
                cls._active_processes[pid]["progress"] = progress
                cls._active_processes[pid]["last_output"] = last_output
                cls._active_processes[pid]["bytes_processed"] = bytes_processed
                runtime = time.time() - cls._active_processes[pid]["start_time"]

                # Calculate ETA if progress > 0
                eta = 0
                if progress > 0:
                    eta = (runtime / progress) * (1.0 - progress)

                cls._active_processes[pid]["runtime"] = runtime
                cls._active_processes[pid]["eta"] = eta

    @classmethod
    def cleanup_process(cls, pid: int):
        """Remove process from active registry"""
        with cls._process_lock:
            if pid in cls._active_processes:
                process_info = cls._active_processes.pop(pid)
                logger.info(f"🧹 CLEANUP: Process {pid} removed from registry")
                return process_info
            return None

    @classmethod
    def get_process_status(cls, pid: int):
        """Get status of a specific process"""
        with cls._process_lock:
            return cls._active_processes.get(pid, None)


class EnhancedCommandExecutor:
    """Enhanced command executor with caching, progress tracking, and better output handling"""

    def __init__(self, command: str, timeout: int = COMMAND_TIMEOUT):
        self.command = command
        self.timeout = timeout
        self.process = None
        self.stdout_data = ""
        self.stderr_data = ""
        self.stdout_thread = None
        self.stderr_thread = None
        self.return_code = None
        self.timed_out = False
        self.start_time = None
        self.end_time = None
        self.telemetry = TelemetryCollector()

    def _read_stdout(self):
        """Thread function to continuously read and display stdout"""
        try:
            for line in iter(self.process.stdout.readline, ''):
                if line:
                    self.stdout_data += line
                    # Suppressed: was flooding terminal with 30K+ assembler lines
                    logger.debug(f"📤 STDOUT: {line.strip()}")
        except Exception as e:
            logger.error(f"Error reading stdout: {e}")

    def _read_stderr(self):
        """Thread function to continuously read and display stderr"""
        try:
            for line in iter(self.process.stderr.readline, ''):
                if line:
                    self.stderr_data += line
                    # Suppressed: too verbose for normal operation
                    logger.debug(f"📥 STDERR: {line.strip()}")
        except Exception as e:
            logger.error(f"Error reading stderr: {e}")

    def _show_progress(self, duration: float):
        """Show enhanced progress indication for long-running commands"""
        if duration > 2:  # Show progress for commands taking more than 2 seconds
            spinner_chars = ['⠋', '⠙', '⠹', '⠸', '⠼', '⠴', '⠦', '⠧', '⠇', '⠏']
            start = time.time()
            i = 0
            last_log = 0

            # Detect tool name from command
            tool_name = ""
            if hasattr(self, 'command') and self.command:
                _cmd = self.command.strip()
                # Skip cd/bash prefixes to find actual tool
                for _part in _cmd.replace('&&', '\n').replace(';', '\n').split('\n'):
                    _p = _part.strip()
                    if _p and not _p.startswith('cd ') and not _p.startswith('#'):
                        tool_name = _p.split()[0].split('/')[-1] if _p.split() else ""
                        break
                if not tool_name:
                    tool_name = _cmd.split()[0].split('/')[-1] if _cmd.split() else ""

            while self.process and self.process.poll() is None:
                elapsed = time.time() - start
                char = spinner_chars[i % len(spinner_chars)]

                # Calculate progress percentage (rough estimate)
                progress_percent = min((elapsed / self.timeout) * 100, 99.9)
                progress_fraction = progress_percent / 100

                # Calculate ETA and format as human-readable string
                eta_str = ""
                if progress_percent > 5:  # Only show ETA after 5% progress
                    eta_secs = ((elapsed / progress_percent) * 100) - elapsed
                    if eta_secs < 60:
                        eta_str = f"{eta_secs:.0f}s"
                    else:
                        eta_str = f"{eta_secs/60:.1f}m"

                # Calculate speed
                bytes_processed = len(self.stdout_data) + len(self.stderr_data)
                speed = f"{bytes_processed/elapsed:.0f} B/s" if elapsed > 0 else "0 B/s"

                # Update process manager with progress
                ProcessManager.update_process_progress(
                    self.process.pid,
                    progress_fraction,
                    f"Running for {elapsed:.1f}s",
                    bytes_processed
                )

                # Build label with tool name suffix
                suffix = f" | {tool_name}" if tool_name else ""

                # Create visual progress bar using ModernVisualEngine
                progress_bar = ModernVisualEngine.render_progress_bar(
                    progress_fraction,
                    width=30,
                    style='blocks',
                    label=f"⚡ PROGRESS {char}",
                    eta=eta_str,
                    speed=f"{speed}{suffix}"
                )

                # Log every ~10 seconds to avoid spam
                if elapsed - last_log >= 10 or elapsed < 1:
                    logger.info(f"{progress_bar}")
                    last_log = elapsed

                time.sleep(1.0)
                i += 1
                if elapsed > self.timeout:
                    break

    def execute(self) -> Dict[str, Any]:
        """Execute the command with enhanced monitoring and output"""
        self.start_time = time.time()

        logger.info(_SEP_BAR)
        logger.info(f"🚀 EXECUTING: {self.command}")
        logger.info(f"⏱️  TIMEOUT: {self.timeout}s | PID: Starting...")

        try:
            self.process = subprocess.Popen(
                self.command,
                shell=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                stdin=subprocess.DEVNULL,  # Prevent commands from waiting on stdin
                text=True,
                bufsize=1
            )

            pid = self.process.pid
            logger.info(f"🆔 PROCESS: PID {pid} started")

            # Register process with ProcessManager (v4.6.1 enhancement)
            ProcessManager.register_process(pid, self.command, self.process)

            # Start threads to read output continuously
            self.stdout_thread = threading.Thread(target=self._read_stdout)
            self.stderr_thread = threading.Thread(target=self._read_stderr)
            self.stdout_thread.daemon = True
            self.stderr_thread.daemon = True
            self.stdout_thread.start()
            self.stderr_thread.start()

            # Start progress tracking in a separate thread
            progress_thread = threading.Thread(target=self._show_progress, args=(self.timeout,))
            progress_thread.daemon = True
            progress_thread.start()

            # Wait for the process to complete or timeout
            try:
                self.return_code = self.process.wait(timeout=self.timeout)
                self.end_time = time.time()

                # Process completed, join the threads
                self.stdout_thread.join(timeout=1)
                self.stderr_thread.join(timeout=1)

                execution_time = self.end_time - self.start_time

                # Cleanup process from registry (v5.0 enhancement)
                ProcessManager.cleanup_process(pid)

                if self.return_code == 0:
                    logger.info(f"\033[38;5;76m✅ SUCCESS\033[0m | Exit: {self.return_code} | Duration: {execution_time:.2f}s")
                    self.telemetry.record_execution(True, execution_time)
                else:
                    logger.warning(f"\033[38;5;208m⚠️  WARNING\033[0m | Exit: {self.return_code} | Duration: {execution_time:.2f}s")
                    self.telemetry.record_execution(False, execution_time)

            except subprocess.TimeoutExpired:
                self.end_time = time.time()
                execution_time = self.end_time - self.start_time

                # Process timed out but we might have partial results
                self.timed_out = True
                logger.warning(f"⏰ TIMEOUT: Command timed out after {self.timeout}s | Terminating PID {self.process.pid}")

                # Try to terminate gracefully first
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    # Force kill if it doesn't terminate
                    logger.error(f"🔪 FORCE KILL: Process {self.process.pid} not responding to termination")
                    self.process.kill()

                self.return_code = -1
                self.telemetry.record_execution(False, execution_time)

            # Always consider it a success if we have output, even with timeout
            success = True if self.timed_out and (self.stdout_data or self.stderr_data) else (self.return_code == 0)

            # Log enhanced final results with summary using ModernVisualEngine
            output_size = len(self.stdout_data) + len(self.stderr_data)
            execution_time = self.end_time - self.start_time if self.end_time else 0

            # Create status summary
            status_icon = "✅" if success else "❌"
            status_color = ModernVisualEngine.COLORS['MATRIX_GREEN'] if success else ModernVisualEngine.COLORS['HACKER_RED']
            timeout_status = f" {ModernVisualEngine.COLORS['WARNING']}[TIMEOUT]{ModernVisualEngine.COLORS['RESET']}" if self.timed_out else ""

            # Log compact summary
            logger.info(f"{status_icon} DONE: exit={self.return_code} | {execution_time:.2f}s | {output_size} bytes{timeout_status}")
            logger.info(_SEP_BAR)

            return {
                "stdout": self.stdout_data,
                "stderr": self.stderr_data,
                "return_code": self.return_code,
                "success": success,
                "timed_out": self.timed_out,
                "partial_results": self.timed_out and (self.stdout_data or self.stderr_data),
                "execution_time": self.end_time - self.start_time if self.end_time else 0,
                "timestamp": datetime.now().isoformat()
            }

        except Exception as e:
            self.end_time = time.time()
            execution_time = self.end_time - self.start_time if self.start_time else 0

            logger.error(f"💥 ERROR: Command execution failed: {str(e)}")
            logger.error(f"🔍 TRACEBACK: {traceback.format_exc()}")
            self.telemetry.record_execution(False, execution_time)

            return {
                "stdout": self.stdout_data,
                "stderr": f"Error executing command: {str(e)}\n{self.stderr_data}",
                "return_code": -1,
                "success": False,
                "timed_out": False,
                "partial_results": bool(self.stdout_data or self.stderr_data),
                "execution_time": execution_time,
                "timestamp": datetime.now().isoformat()
            }
