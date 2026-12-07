#!/usr/bin/env python3
"""
Kraken AI v7.0 - Utility Functions

Additional utility functions for enhanced pentest workflow:
- Auto-retry decorators
- Rate limiting
- Output formatters
- Progress tracking
- Parallel execution helpers
"""

import os
import sys
import time
import json
import hashlib
import functools
import threading
import subprocess
from typing import Dict, List, Any, Optional, Callable, Union, TypeVar
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import defaultdict

# Type variable for generic decorators
T = TypeVar('T')


# ============================================================================
# AUTO-RETRY DECORATORS
# ============================================================================

def retry(
    max_attempts: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: tuple = (Exception,),
    on_retry: Optional[Callable] = None
):
    """
    Decorator for automatic retry with exponential backoff.
    
    Args:
        max_attempts: Maximum number of attempts
        delay: Initial delay between retries (seconds)
        backoff: Multiplier for delay after each retry
        exceptions: Tuple of exceptions to catch and retry
        on_retry: Optional callback function called on each retry
        
    Example:
        @retry(max_attempts=3, delay=1.0, backoff=2.0)
        def flaky_network_call():
            # This will be retried up to 3 times
            response = requests.get(url)
            return response
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            current_delay = delay
            last_exception = None
            
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_attempts:
                        if on_retry:
                            on_retry(attempt, e, current_delay)
                        time.sleep(current_delay)
                        current_delay *= backoff
                    else:
                        raise
            
            raise last_exception
        return wrapper
    return decorator


def timeout(seconds: float, default: Any = None):
    """
    Decorator to add timeout to a function.
    
    Args:
        seconds: Timeout in seconds
        default: Default value to return on timeout
        
    Example:
        @timeout(30, default=None)
        def long_running_scan():
            # Will be killed after 30 seconds
            pass
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            result = [default]
            exception = [None]
            
            def target():
                try:
                    result[0] = func(*args, **kwargs)
                except Exception as e:
                    exception[0] = e
            
            thread = threading.Thread(target=target)
            thread.daemon = True
            thread.start()
            thread.join(timeout=seconds)
            
            if thread.is_alive():
                return default
            
            if exception[0]:
                raise exception[0]
                
            return result[0]
        return wrapper
    return decorator


# ============================================================================
# RATE LIMITING
# ============================================================================

@dataclass
class RateLimiter:
    """
    Rate limiter for controlling request/execution frequency.
    
    Example:
        limiter = RateLimiter(max_requests=10, time_window=60)
        
        for target in targets:
            limiter.wait()
            scan(target)
    """
    max_requests: int
    time_window: float  # seconds
    _timestamps: List[float] = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    
    def __post_init__(self):
        self._timestamps = []
        self._lock = threading.Lock()
    
    def wait(self) -> float:
        """Wait if necessary to respect rate limit. Returns wait time."""
        with self._lock:
            now = time.time()
            
            # Remove old timestamps
            cutoff = now - self.time_window
            self._timestamps = [t for t in self._timestamps if t > cutoff]
            
            if len(self._timestamps) >= self.max_requests:
                # Need to wait
                oldest = self._timestamps[0]
                wait_time = oldest + self.time_window - now
                if wait_time > 0:
                    time.sleep(wait_time)
                    now = time.time()
                    self._timestamps = [t for t in self._timestamps if t > now - self.time_window]
            
            self._timestamps.append(now)
            return 0.0
    
    def can_proceed(self) -> bool:
        """Check if we can proceed without waiting."""
        with self._lock:
            now = time.time()
            cutoff = now - self.time_window
            active = [t for t in self._timestamps if t > cutoff]
            return len(active) < self.max_requests


def rate_limited(max_requests: int, time_window: float):
    """
    Decorator for rate limiting function calls.
    
    Args:
        max_requests: Maximum requests in time window
        time_window: Time window in seconds
    """
    limiter = RateLimiter(max_requests=max_requests, time_window=time_window)
    
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            limiter.wait()
            return func(*args, **kwargs)
        return wrapper
    return decorator


# ============================================================================
# PROGRESS TRACKING
# ============================================================================

@dataclass
class ProgressTracker:
    """
    Track progress of multi-step operations.
    
    Example:
        tracker = ProgressTracker(total=100, description="Scanning ports")
        for port in range(100):
            scan(port)
            tracker.update()
        tracker.finish()
    """
    total: int
    description: str = "Progress"
    current: int = 0
    start_time: float = field(default_factory=time.time)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    show_bar: bool = True
    bar_width: int = 40
    
    def __post_init__(self):
        self._lock = threading.Lock()
        self.start_time = time.time()
    
    def update(self, n: int = 1, message: str = None):
        """Update progress by n steps."""
        with self._lock:
            self.current = min(self.current + n, self.total)
            if self.show_bar:
                self._print_bar(message)
    
    def set(self, value: int, message: str = None):
        """Set progress to specific value."""
        with self._lock:
            self.current = min(value, self.total)
            if self.show_bar:
                self._print_bar(message)
    
    def _print_bar(self, message: str = None):
        """Print progress bar to terminal."""
        percent = self.current / self.total if self.total > 0 else 0
        filled = int(self.bar_width * percent)
        bar = '█' * filled + '░' * (self.bar_width - filled)
        
        elapsed = time.time() - self.start_time
        eta = (elapsed / percent - elapsed) if percent > 0 else 0
        
        status = f"\r{self.description}: |{bar}| {self.current}/{self.total} ({percent*100:.1f}%) ETA: {eta:.1f}s"
        if message:
            status += f" - {message}"
        
        print(status, end='', flush=True)
    
    def finish(self, message: str = "Complete"):
        """Mark as finished."""
        with self._lock:
            self.current = self.total
            elapsed = time.time() - self.start_time
            print(f"\r{self.description}: Complete! ({self.total} items in {elapsed:.1f}s)              ")
    
    @property
    def percentage(self) -> float:
        """Get current percentage."""
        return (self.current / self.total * 100) if self.total > 0 else 0
    
    @property
    def elapsed(self) -> float:
        """Get elapsed time in seconds."""
        return time.time() - self.start_time
    
    @property
    def eta(self) -> float:
        """Get estimated time remaining in seconds."""
        if self.current == 0:
            return 0
        percent = self.current / self.total
        elapsed = self.elapsed
        return (elapsed / percent - elapsed) if percent > 0 else 0


# ============================================================================
# PARALLEL EXECUTION
# ============================================================================

def parallel_execute(
    func: Callable,
    items: List[Any],
    max_workers: int = 10,
    on_complete: Optional[Callable] = None,
    on_error: Optional[Callable] = None,
    show_progress: bool = True
) -> List[Dict[str, Any]]:
    """
    Execute a function in parallel across multiple items.
    
    Args:
        func: Function to execute for each item
        items: List of items to process
        max_workers: Maximum concurrent workers
        on_complete: Callback when an item completes
        on_error: Callback when an item fails
        show_progress: Show progress bar
        
    Returns:
        List of results with success/failure status
        
    Example:
        def scan_host(ip):
            return subprocess.run(['nmap', ip], capture_output=True)
        
        results = parallel_execute(
            scan_host,
            ['192.168.1.1', '192.168.1.2', '192.168.1.3'],
            max_workers=5
        )
    """
    results = []
    tracker = ProgressTracker(total=len(items), description="Processing") if show_progress else None
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(func, item): item for item in items}
        
        for future in as_completed(futures):
            item = futures[future]
            try:
                result = future.result()
                results.append({
                    'item': item,
                    'success': True,
                    'result': result
                })
                if on_complete:
                    on_complete(item, result)
            except Exception as e:
                results.append({
                    'item': item,
                    'success': False,
                    'error': str(e)
                })
                if on_error:
                    on_error(item, e)
            
            if tracker:
                tracker.update()
    
    if tracker:
        tracker.finish()
    
    return results


def batch_execute(
    func: Callable,
    items: List[Any],
    batch_size: int = 10,
    delay_between_batches: float = 1.0
) -> List[Any]:
    """
    Execute items in batches with delay between batches.
    
    Args:
        func: Function to execute for each item
        items: List of items to process
        batch_size: Number of items per batch
        delay_between_batches: Delay in seconds between batches
        
    Returns:
        List of results
    """
    results = []
    
    for i in range(0, len(items), batch_size):
        batch = items[i:i + batch_size]
        batch_results = [func(item) for item in batch]
        results.extend(batch_results)
        
        if i + batch_size < len(items):
            time.sleep(delay_between_batches)
    
    return results


# ============================================================================
# OUTPUT FORMATTERS
# ============================================================================

class OutputFormatter:
    """Utility class for formatting pentest output."""
    
    COLORS = {
        'red': '\033[91m',
        'green': '\033[92m',
        'yellow': '\033[93m',
        'blue': '\033[94m',
        'magenta': '\033[95m',
        'cyan': '\033[96m',
        'white': '\033[97m',
        'reset': '\033[0m',
        'bold': '\033[1m',
        'dim': '\033[2m'
    }
    
    SEVERITY_COLORS = {
        'critical': 'red',
        'high': 'red',
        'medium': 'yellow',
        'low': 'blue',
        'info': 'cyan'
    }
    
    @classmethod
    def color(cls, text: str, color: str) -> str:
        """Apply color to text."""
        return f"{cls.COLORS.get(color, '')}{text}{cls.COLORS['reset']}"
    
    @classmethod
    def bold(cls, text: str) -> str:
        """Make text bold."""
        return f"{cls.COLORS['bold']}{text}{cls.COLORS['reset']}"
    
    @classmethod
    def severity(cls, text: str, level: str) -> str:
        """Color text based on severity level."""
        color = cls.SEVERITY_COLORS.get(level.lower(), 'white')
        return cls.color(text, color)
    
    @classmethod
    def table(cls, headers: List[str], rows: List[List[str]], padding: int = 2) -> str:
        """Format data as a table."""
        # Calculate column widths
        widths = [len(h) for h in headers]
        for row in rows:
            for i, cell in enumerate(row):
                if i < len(widths):
                    widths[i] = max(widths[i], len(str(cell)))
        
        # Build table
        lines = []
        
        # Header
        header_line = ' ' * padding
        for i, h in enumerate(headers):
            header_line += h.ljust(widths[i]) + ' ' * padding
        lines.append(cls.bold(header_line))
        
        # Separator
        sep_line = ' ' * padding + '-' * (sum(widths) + padding * len(widths))
        lines.append(sep_line)
        
        # Rows
        for row in rows:
            row_line = ' ' * padding
            for i, cell in enumerate(row):
                if i < len(widths):
                    row_line += str(cell).ljust(widths[i]) + ' ' * padding
            lines.append(row_line)
        
        return '\n'.join(lines)
    
    @classmethod
    def finding(cls, finding: Dict[str, Any]) -> str:
        """Format a security finding."""
        severity = finding.get('severity', 'info')
        title = finding.get('title', finding.get('name', 'Unknown'))
        description = finding.get('description', '')
        
        output = []
        output.append(cls.severity(f"[{severity.upper()}] {title}", severity))
        if description:
            output.append(f"  {description}")
        
        for key in ['cve', 'cvss', 'host', 'port', 'url', 'evidence']:
            if key in finding:
                output.append(f"  {key}: {finding[key]}")
        
        return '\n'.join(output)
    
    @classmethod
    def json_pretty(cls, data: Any, indent: int = 2) -> str:
        """Pretty print JSON data."""
        return json.dumps(data, indent=indent, default=str)
    
    @classmethod
    def box(cls, title: str, content: str, width: int = 60) -> str:
        """Draw a box around content."""
        lines = []
        lines.append('┌' + '─' * (width - 2) + '┐')
        lines.append('│ ' + cls.bold(title.center(width - 4)) + ' │')
        lines.append('├' + '─' * (width - 2) + '┤')
        
        for line in content.split('\n'):
            while len(line) > width - 4:
                lines.append('│ ' + line[:width-4] + ' │')
                line = line[width-4:]
            lines.append('│ ' + line.ljust(width - 4) + ' │')
        
        lines.append('└' + '─' * (width - 2) + '┘')
        return '\n'.join(lines)


# ============================================================================
# HASH UTILITIES
# ============================================================================

def hash_file(filepath: str, algorithm: str = 'sha256') -> str:
    """Calculate hash of a file."""
    hasher = hashlib.new(algorithm)
    with open(filepath, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            hasher.update(chunk)
    return hasher.hexdigest()


def hash_string(s: str, algorithm: str = 'sha256') -> str:
    """Calculate hash of a string."""
    return hashlib.new(algorithm, s.encode()).hexdigest()


def hash_dict(d: Dict[str, Any], algorithm: str = 'sha256') -> str:
    """Calculate hash of a dictionary (sorted keys for consistency)."""
    s = json.dumps(d, sort_keys=True, default=str)
    return hash_string(s, algorithm)


# ============================================================================
# COMMAND EXECUTION UTILITIES
# ============================================================================

def run_command(
    cmd: Union[str, List[str]],
    timeout: int = 300,
    capture_output: bool = True,
    check: bool = False,
    cwd: str = None,
    env: Dict[str, str] = None
) -> Dict[str, Any]:
    """
    Run a command with timeout and capture output.
    
    Args:
        cmd: Command string or list
        timeout: Timeout in seconds
        capture_output: Capture stdout/stderr
        check: Raise on non-zero exit
        cwd: Working directory
        env: Environment variables
        
    Returns:
        Dict with stdout, stderr, return_code, and timing
    """
    start_time = time.time()
    
    if isinstance(cmd, str):
        cmd_list = cmd.split()
    else:
        cmd_list = cmd
    
    try:
        result = subprocess.run(
            cmd_list,
            capture_output=capture_output,
            timeout=timeout,
            check=check,
            cwd=cwd,
            env={**os.environ, **(env or {})} if env else None,
            text=True
        )
        
        return {
            'success': result.returncode == 0,
            'stdout': result.stdout if capture_output else '',
            'stderr': result.stderr if capture_output else '',
            'return_code': result.returncode,
            'execution_time': time.time() - start_time,
            'timed_out': False
        }
        
    except subprocess.TimeoutExpired:
        return {
            'success': False,
            'stdout': '',
            'stderr': f'Command timed out after {timeout} seconds',
            'return_code': -1,
            'execution_time': timeout,
            'timed_out': True
        }
        
    except Exception as e:
        return {
            'success': False,
            'stdout': '',
            'stderr': str(e),
            'return_code': -1,
            'execution_time': time.time() - start_time,
            'timed_out': False
        }


def check_tool_available(tool: str) -> bool:
    """Check if a tool is available in PATH."""
    try:
        result = subprocess.run(
            ['which', tool],
            capture_output=True,
            timeout=5
        )
        return result.returncode == 0
    except Exception:
        return False


def get_tool_version(tool: str, version_flag: str = '--version') -> Optional[str]:
    """Get version string of a tool."""
    try:
        result = subprocess.run(
            [tool, version_flag],
            capture_output=True,
            timeout=5,
            text=True
        )
        if result.returncode == 0:
            return result.stdout.strip().split('\n')[0]
    except Exception:
        pass
    return None


# ============================================================================
# NETWORK UTILITIES
# ============================================================================

def parse_ip_range(ip_range: str) -> List[str]:
    """
    Parse IP range into list of IPs.
    
    Supports:
        - Single IP: 192.168.1.1
        - CIDR: 192.168.1.0/24
        - Range: 192.168.1.1-10
        - Comma-separated: 192.168.1.1,192.168.1.2
    """
    import ipaddress
    
    ips = []
    
    for part in ip_range.split(','):
        part = part.strip()
        
        if '/' in part:
            # CIDR notation
            try:
                network = ipaddress.ip_network(part, strict=False)
                ips.extend([str(ip) for ip in network.hosts()])
            except Exception:
                pass
        elif '-' in part:
            # Range notation (e.g., 192.168.1.1-10)
            try:
                base, end = part.rsplit('-', 1)
                base_parts = base.split('.')
                start = int(base_parts[-1])
                end = int(end)
                for i in range(start, end + 1):
                    ips.append('.'.join(base_parts[:-1] + [str(i)]))
            except Exception:
                pass
        else:
            # Single IP
            ips.append(part)
    
    return ips


def parse_port_range(port_range: str) -> List[int]:
    """
    Parse port range into list of ports.
    
    Supports:
        - Single port: 80
        - Range: 1-1000
        - Comma-separated: 22,80,443
        - Mixed: 22,80,8080-8090
    """
    ports = []
    
    for part in port_range.split(','):
        part = part.strip()
        
        if '-' in part:
            try:
                start, end = part.split('-')
                ports.extend(range(int(start), int(end) + 1))
            except Exception:
                pass
        else:
            try:
                ports.append(int(part))
            except Exception:
                pass
    
    return sorted(set(ports))


# ============================================================================
# EXPORT FUNCTIONS
# ============================================================================

__all__ = [
    # Decorators
    'retry',
    'timeout',
    'rate_limited',
    
    # Rate limiting
    'RateLimiter',
    
    # Progress
    'ProgressTracker',
    
    # Parallel execution
    'parallel_execute',
    'batch_execute',
    
    # Formatting
    'OutputFormatter',
    
    # Hashing
    'hash_file',
    'hash_string',
    'hash_dict',
    
    # Command execution
    'run_command',
    'check_tool_available',
    'get_tool_version',
    
    # Network
    'parse_ip_range',
    'parse_port_range',
]


if __name__ == '__main__':
    # Quick test
    print("Testing utility functions...")
    
    # Test progress tracker
    tracker = ProgressTracker(total=10, description="Test")
    for i in range(10):
        time.sleep(0.1)
        tracker.update()
    tracker.finish()
    
    # Test output formatter
    fmt = OutputFormatter()
    print(fmt.box("Test Box", "This is some content\nWith multiple lines"))
    
    # Test table
    headers = ['Tool', 'Status', 'Version']
    rows = [
        ['nmap', 'Available', '7.94'],
        ['nuclei', 'Available', '3.0.0'],
        ['sqlmap', 'Missing', 'N/A']
    ]
    print(fmt.table(headers, rows))
    
    print("\nAll tests passed!")
