# Kraken AI v7.0

## Enhanced Penetration Testing Framework with Context Persistence

### Overview

Kraken AI v7.0 is a comprehensive penetration testing framework that integrates 100+ security tools with AI-driven decision making. The v7.0 release introduces **Context Persistence** - ensuring that long-running tasks never lose their state.

### New in v7.0

#### 🔄 Context Persistence System

The biggest addition in v7.0 is the Context Persistence System, which ensures that:

- **Session state is never lost** - All findings, tool executions, and progress are automatically saved
- **Tasks can be resumed** - Checkpoints allow you to pick up exactly where you left off
- **Conversation history is preserved** - Full conversation memory with intelligent summarization

```python
from core.context_persistence import SessionManager, ContextConfig

# Initialize with custom directory
config = ContextConfig(base_dir="/path/to/sessions")
manager = SessionManager(config)

# Create a session
session = manager.create_session(
    target="example.com",
    objective="comprehensive"
)

# Work is automatically saved
manager.add_tool_execution("nmap", {"ports": [22, 80, 443]})
manager.add_finding({
    "type": "vulnerability",
    "severity": "high",
    "cve": "CVE-2024-0001"
})

# Create manual checkpoints for long tasks
manager.checkpoints.create_checkpoint(
    task_id="scan-001",
    task_name="Full Port Scan",
    current_step=500,
    total_steps=65535,
    state_data={"last_scanned_port": 500}
)

# Session auto-saves, or save manually
manager.save_session()

# Later, resume from saved session
manager.load_session(session.session_id)
```

#### 📝 Task Logging System

Comprehensive logging with persistence to disk:

```python
from core.task_logging import TaskLogger, LogConfig, TaskStatus

# Initialize
config = LogConfig(base_dir="/path/to/logs")
logger = TaskLogger(config)

# Start a task
task = logger.start_task(
    task_name="nuclei_scan",
    target="example.com",
    tool="nuclei"
)

# Log at various levels
logger.info("Starting vulnerability scan")
logger.warning("Rate limiting detected")
logger.success("Found 3 vulnerabilities")
logger.error("Connection timeout")

# End task
logger.end_task(task_id=task.task_id, status=TaskStatus.COMPLETED)

# Query logs
recent = logger.get_recent_entries(count=100)
filtered = logger.query_logs(level=LogLevel.ERROR, since="2024-01-01")
```

### Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Kraken AI v7.0                           │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────────┐  ┌─────────────────┐  ┌──────────────┐ │
│  │  MCP Client     │  │  Flask API      │  │  AI Engine   │ │
│  │  (kraken_mcp.py) │  │  (kraken_server) │  │  (decision)  │ │
│  └────────┬────────┘  └────────┬────────┘  └──────┬───────┘ │
│           │                    │                   │         │
│  ┌────────▼────────────────────▼───────────────────▼───────┐ │
│  │                    Core Module                           │ │
│  ├─────────────────┬─────────────────┬─────────────────────┤ │
│  │ Context         │ Task Logging    │ Error Handler       │ │
│  │ Persistence     │ System          │ + Recovery          │ │
│  └─────────────────┴─────────────────┴─────────────────────┘ │
│           │                    │                   │         │
│  ┌────────▼────────────────────▼───────────────────▼───────┐ │
│  │                   Storage Layer                          │ │
│  │  [Sessions]  [Checkpoints]  [Logs]  [Cache]             │ │
│  └─────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

### Installation

```bash
# Clone the repository
git clone https://github.com/kraken/kraken-ai.git
cd kraken-ai

# Install dependencies
pip install -r requirements.txt

# Optional: Start Redis for distributed caching
docker run -d -p 6379:6379 redis:alpine
```

### Quick Start

#### As MCP Client (for AI Agents)

```bash
# Start the MCP server
python kraken_mcp_v7.py

# Or with Claude Desktop, add to config:
{
  "mcpServers": {
    "kraken-ai": {
      "command": "python",
      "args": ["/path/to/kraken_mcp_v7.py"]
    }
  }
}
```

#### As Flask API

```bash
# Start the API server
python kraken_server.py

# API is available at http://localhost:5000
```

### Directory Structure

```
kraken-ai/
├── kraken_mcp.py          # Original MCP client
├── kraken_mcp_v7.py       # Enhanced MCP client with context persistence
├── kraken_server.py       # Flask API server
├── core/
│   ├── __init__.py       # Core module exports
│   ├── context_persistence.py   # NEW: Session & checkpoint management
│   ├── task_logging.py          # NEW: Task logging system
│   ├── visual.py         # Terminal visual engine
│   ├── cache.py          # Caching system
│   ├── telemetry.py      # Telemetry collection
│   ├── error_handler.py  # Error handling & recovery
│   ├── degradation.py    # Graceful degradation
│   └── execution.py      # Command execution
├── agents/
│   ├── ai_intelligence.py    # AI decision engine
│   ├── advanced_features.py  # PentestChain, Fuzzer, CTF Solver
│   └── decision_engine.py    # Target profiling & tool selection
├── tools/                # Tool wrappers
├── api/                  # API blueprints
├── config/               # Configuration
└── tests/
    ├── test_context_persistence.py  # NEW: Context persistence tests
    └── test_task_logging.py         # NEW: Task logging tests
```

### Supported Tools (100+)

#### Reconnaissance
- Nmap, Rustscan, Masscan (port scanning)
- Subfinder, Amass (subdomain enumeration)
- Katana, Gau, Waybackurls (URL discovery)
- Httpx (HTTP probing)

#### Web Application Testing
- Nuclei (vulnerability scanning)
- SQLMap (SQL injection)
- Dalfox (XSS scanning)
- FFuf, Feroxbuster (fuzzing)
- Nikto (web server scanning)

#### Network
- NetExec, SMBMap (SMB enumeration)
- Enum4linux-ng (Active Directory)
- Hydra (brute forcing)

#### Binary Analysis
- Radare2, Ghidra (reverse engineering)
- Checksec, Binwalk (binary analysis)
- Pwntools, Ropper (exploitation)

#### Cloud Security
- Prowler (AWS security)
- Scout Suite (multi-cloud)
- Trivy, Checkov (container/IaC scanning)

### API Examples

#### Create Attack Chain

```python
# Using the MCP client
result = await mcp_kraken_create_attack_chain_ai(
    target="example.com",
    objective="comprehensive"
)
```

#### Smart Scan

```python
# AI-driven tool selection and execution
result = await mcp_kraken_intelligent_smart_scan(
    target="192.168.1.0/24",
    objective="quick",
    max_tools=5
)
```

### Configuration

#### Context Persistence Configuration

```python
from core.context_persistence import ContextConfig

config = ContextConfig(
    base_dir="./sessions",                # Where to store sessions
    max_checkpoints_per_task=50,          # Max checkpoints per task
    checkpoint_interval_seconds=30,        # Auto-checkpoint interval
    max_conversation_history=1000,         # Max conversation messages
    compress_after_mb=5.0,                # Compress large states
    auto_save_interval=60,                # Auto-save interval (seconds)
    session_timeout_hours=24,             # Session expiry
    enable_distributed_sync=False,        # Enable Redis sync
    redis_url=None                        # Redis URL if enabled
)
```

#### Task Logging Configuration

```python
from core.task_logging import LogConfig

config = LogConfig(
    base_dir="./logs",                    # Where to store logs
    max_log_file_size_mb=50.0,           # Max log file size
    max_log_files=100,                   # Max log files to keep
    retention_days=30,                   # Log retention period
    enable_compression=True,             # Compress old logs
    enable_real_time_streaming=True,     # Stream logs in real-time
    buffer_size=1000                     # In-memory buffer size
)
```

### Testing

```bash
# Run all tests
python -m pytest tests/ -v

# Run specific test file
python tests/test_context_persistence.py
python tests/test_task_logging.py

# Quick verification
python -c "from core.context_persistence import SessionManager; print('OK')"
```

### Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests
5. Submit a pull request

### License

MIT License

### Support

- GitHub Issues: [github.com/kraken/kraken-ai/issues](https://github.com/kraken/kraken-ai/issues)
- Documentation: [github.com](https://github.com)

---

**Kraken AI v7.0** - Never lose context again.
