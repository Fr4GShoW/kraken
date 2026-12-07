#!/usr/bin/env python3
"""
Tests for the Command Awareness Engine

These tests verify the functionality of:
- CommandAwarenessEngine
- ResultAnalyzer
- BacktrackEngine
- CorrelationEngine
- BackgroundTaskMonitor
- AwareCommandExecutor
"""

import pytest
import time
import os
import tempfile
import shutil
from pathlib import Path

# Import the modules we're testing
from core.awareness_engine import (
    CommandAwarenessEngine,
    CommandRecord,
    BackgroundTask,
    CommandStatus,
    TaskPriority,
    AwarenessConfig,
    ResultAnalyzer,
    BacktrackEngine,
    CorrelationEngine,
    BackgroundTaskMonitor,
    get_awareness_engine,
    init_awareness_engine
)

from core.aware_command_executor import (
    AwareCommandExecutor,
    AwareProcessManager,
    execute_with_awareness
)


class TestAwarenessConfig:
    """Tests for AwarenessConfig"""
    
    def test_default_config(self):
        config = AwarenessConfig()
        assert config.base_dir == "./awareness"
        assert config.max_command_history == 10000
        assert config.result_analysis_enabled == True
        assert config.auto_backtrack_enabled == True
    
    def test_custom_config(self):
        config = AwarenessConfig(
            base_dir="/tmp/custom",
            max_command_history=500,
            result_analysis_enabled=False
        )
        assert config.base_dir == "/tmp/custom"
        assert config.max_command_history == 500
        assert config.result_analysis_enabled == False


class TestResultAnalyzer:
    """Tests for ResultAnalyzer"""
    
    def setup_method(self):
        self.analyzer = ResultAnalyzer()
    
    def test_analyze_nmap_output(self):
        """Test analysis of nmap output"""
        record = CommandRecord(
            command_id="test_001",
            command="nmap -sV 192.168.1.1",
            tool="nmap",
            target="192.168.1.1",
            status=CommandStatus.COMPLETED,
            started_at="2026-01-21T10:00:00",
            completed_at="2026-01-21T10:00:05",
            return_code=0,
            execution_time=5.0,
            stdout_summary="22/tcp open ssh\n80/tcp open http\n443/tcp open https",
            stderr_summary=""
        )
        
        insights = self.analyzer.analyze(record)
        
        assert len(insights) > 0
        assert any("open port" in i.lower() for i in insights)
    
    def test_analyze_failed_command(self):
        """Test analysis of failed command"""
        record = CommandRecord(
            command_id="test_002",
            command="nmap -sV 192.168.1.1",
            tool="nmap",
            target="192.168.1.1",
            status=CommandStatus.FAILED,
            started_at="2026-01-21T10:00:00",
            completed_at="2026-01-21T10:00:05",
            return_code=1,
            execution_time=5.0,
            stdout_summary="",
            stderr_summary="permission denied"
        )
        
        insights = self.analyzer.analyze(record)
        
        assert any("permission" in i.lower() for i in insights)
    
    def test_suggest_follow_up_nmap(self):
        """Test follow-up suggestions for nmap"""
        record = CommandRecord(
            command_id="test_003",
            command="nmap -sV 192.168.1.1",
            tool="nmap",
            target="192.168.1.1",
            status=CommandStatus.COMPLETED,
            started_at="2026-01-21T10:00:00",
            return_code=0,
            stdout_summary="80/tcp open http\n22/tcp open ssh"
        )
        
        suggestions = self.analyzer.suggest_follow_up(record)
        
        assert len(suggestions) > 0
        tools_suggested = [s["tool"] for s in suggestions]
        assert "nuclei" in tools_suggested or "gobuster" in tools_suggested


class TestBacktrackEngine:
    """Tests for BacktrackEngine"""
    
    def setup_method(self):
        self.engine = BacktrackEngine()
    
    def test_should_backtrack_timeout(self):
        """Test backtrack detection for timeout"""
        record = CommandRecord(
            command_id="test_004",
            command="sqlmap -u http://test.com/page?id=1",
            tool="sqlmap",
            target="http://test.com",
            status=CommandStatus.TIMEOUT,
            started_at="2026-01-21T10:00:00",
            return_code=-1,
            stdout_summary="",
            stderr_summary="connection timeout"
        )
        
        should_bt, reason = self.engine.should_backtrack(record)
        
        assert should_bt == True
        assert reason in ["timeout", "connection_refused"]
    
    def test_should_backtrack_rate_limit(self):
        """Test backtrack detection for rate limit"""
        record = CommandRecord(
            command_id="test_005",
            command="gobuster dir -u http://test.com",
            tool="gobuster",
            target="http://test.com",
            status=CommandStatus.FAILED,
            started_at="2026-01-21T10:00:00",
            return_code=1,
            stdout_summary="",
            stderr_summary="429 Too Many Requests - rate limit exceeded"
        )
        
        should_bt, reason = self.engine.should_backtrack(record)
        
        assert should_bt == True
        assert reason == "rate_limit"


class TestCorrelationEngine:
    """Tests for CorrelationEngine"""
    
    def setup_method(self):
        self.engine = CorrelationEngine()
    
    def test_correlate_by_target(self):
        """Test correlation by target"""
        commands = [
            CommandRecord(
                command_id="corr_001",
                command="nmap 192.168.1.1",
                tool="nmap",
                target="192.168.1.1",
                status=CommandStatus.COMPLETED,
                started_at="2026-01-21T10:00:00"
            ),
            CommandRecord(
                command_id="corr_002",
                command="gobuster dir -u http://192.168.1.1",
                tool="gobuster",
                target="192.168.1.1",
                status=CommandStatus.COMPLETED,
                started_at="2026-01-21T10:01:00"
            ),
            CommandRecord(
                command_id="corr_003",
                command="nmap 10.0.0.1",
                tool="nmap",
                target="10.0.0.1",
                status=CommandStatus.COMPLETED,
                started_at="2026-01-21T10:02:00"
            )
        ]
        
        clusters = self.engine.correlate(commands)
        
        # Should have at least one cluster for 192.168.1.1
        target_clusters = [c for c in clusters if c.target == "192.168.1.1"]
        assert len(target_clusters) >= 1


class TestCommandAwarenessEngine:
    """Tests for CommandAwarenessEngine"""
    
    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        """Setup test environment"""
        self.test_dir = tmp_path / "awareness_test"
        self.test_dir.mkdir()
        
        self.config = AwarenessConfig(
            base_dir=str(self.test_dir),
            max_command_history=100,
            result_analysis_enabled=True,
            auto_backtrack_enabled=True
        )
        
        self.engine = CommandAwarenessEngine(self.config)
    
    def teardown_method(self):
        """Cleanup after tests"""
        if hasattr(self, 'engine'):
            self.engine.stop()
    
    def test_record_command_start(self):
        """Test recording command start"""
        cmd_id = self.engine.record_command_start(
            command="nmap -sV 192.168.1.1",
            tool="nmap",
            target="192.168.1.1"
        )
        
        assert cmd_id is not None
        assert cmd_id.startswith("cmd_")
        
        record = self.engine.get_command(cmd_id)
        assert record is not None
        assert record.tool == "nmap"
        assert record.target == "192.168.1.1"
        assert record.status == CommandStatus.RUNNING
    
    def test_record_command_complete(self):
        """Test recording command completion"""
        cmd_id = self.engine.record_command_start(
            command="nmap -sV 192.168.1.1",
            tool="nmap",
            target="192.168.1.1"
        )
        
        record = self.engine.record_command_complete(
            cmd_id,
            return_code=0,
            stdout="22/tcp open ssh",
            stderr="",
            execution_time=5.0
        )
        
        assert record.status == CommandStatus.COMPLETED
        assert record.return_code == 0
        assert record.execution_time == 5.0
    
    def test_get_recent_commands(self):
        """Test getting recent commands"""
        # Add several commands
        for i in range(5):
            cmd_id = self.engine.record_command_start(
                command=f"test command {i}",
                tool="test",
                target="localhost"
            )
            self.engine.record_command_complete(cmd_id, 0)
        
        recent = self.engine.get_recent_commands(3)
        
        assert len(recent) == 3
    
    def test_get_commands_by_tool(self):
        """Test getting commands by tool"""
        self.engine.record_command_start("nmap scan", tool="nmap", target="host1")
        self.engine.record_command_start("gobuster scan", tool="gobuster", target="host1")
        self.engine.record_command_start("nmap scan 2", tool="nmap", target="host2")
        
        nmap_commands = self.engine.get_commands_by_tool("nmap")
        
        assert len(nmap_commands) == 2
    
    def test_search_commands(self):
        """Test searching commands"""
        cmd1 = self.engine.record_command_start(
            command="nmap -sV 192.168.1.1",
            tool="nmap",
            target="192.168.1.1"
        )
        self.engine.record_command_complete(cmd1, 0, stdout="22/tcp open ssh")
        
        results = self.engine.search_commands("ssh")
        
        assert len(results) >= 1
    
    def test_set_and_get_context(self):
        """Test context management"""
        self.engine.set_context(session_id="test_session", target="test.com")
        
        context = self.engine.get_context()
        
        assert context["session_id"] == "test_session"
        assert context["target"] == "test.com"
    
    def test_get_full_awareness(self):
        """Test getting full awareness state"""
        self.engine.set_context(session_id="test", target="localhost")
        
        cmd_id = self.engine.record_command_start(
            command="test command",
            tool="test",
            target="localhost"
        )
        self.engine.record_command_complete(cmd_id, 0)
        
        state = self.engine.get_full_awareness()
        
        assert "context" in state
        assert "statistics" in state
        assert "recent_commands" in state
        assert state["statistics"]["total_commands"] >= 1
    
    def test_statistics(self):
        """Test statistics collection"""
        # Add a successful command
        cmd1 = self.engine.record_command_start("success", "test")
        self.engine.record_command_complete(cmd1, 0)
        
        # Add a failed command
        cmd2 = self.engine.record_command_start("fail_cmd", "nmap")
        self.engine.record_command_complete(cmd2, 1)
        
        stats = self.engine.get_statistics()
        
        assert stats["total_commands"] >= 2
        assert stats["successful_commands"] >= 1
        assert stats["failed_commands"] >= 1


class TestAwareCommandExecutor:
    """Tests for AwareCommandExecutor"""
    
    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        """Setup test environment"""
        self.test_dir = tmp_path / "executor_test"
        self.test_dir.mkdir()
        
        config = AwarenessConfig(base_dir=str(self.test_dir))
        self.engine = init_awareness_engine(config)
        self.engine.start()
    
    def teardown_method(self):
        """Cleanup after tests"""
        if hasattr(self, 'engine'):
            self.engine.stop()
    
    def test_tool_detection(self):
        """Test automatic tool detection"""
        executor = AwareCommandExecutor("nmap -sV 192.168.1.1")
        assert executor.tool == "nmap"
        
        executor = AwareCommandExecutor("sqlmap -u http://test.com")
        assert executor.tool == "sqlmap"
        
        executor = AwareCommandExecutor("gobuster dir -u http://test.com")
        assert executor.tool == "gobuster"
    
    def test_target_detection(self):
        """Test automatic target detection"""
        executor = AwareCommandExecutor("nmap 192.168.1.1")
        assert executor.target == "192.168.1.1"
        
        executor = AwareCommandExecutor("curl https://example.com/path")
        assert "example.com" in executor.target
    
    def test_execute_simple_command(self):
        """Test executing a simple command"""
        result = execute_with_awareness("echo 'test'", timeout=30)
        
        assert result["success"] == True
        assert "test" in result["stdout"]
        assert result["command_id"] is not None
    
    def test_execute_failed_command(self):
        """Test executing a failing command"""
        result = execute_with_awareness("exit 1", timeout=30)
        
        assert result["success"] == False
        assert result["return_code"] == 1


class TestBackgroundTaskMonitor:
    """Tests for BackgroundTaskMonitor"""
    
    def setup_method(self):
        self.monitor = BackgroundTaskMonitor()
    
    def teardown_method(self):
        self.monitor.stop_monitoring()
    
    def test_add_task(self):
        """Test adding a background task"""
        task = BackgroundTask(
            task_id="bg_001",
            command_id="cmd_001",
            command="long running command",
            tool="sqlmap",
            target="test.com",
            started_at="2026-01-21T10:00:00",
            pid=12345
        )
        
        task_id = self.monitor.add_task(task)
        
        assert task_id == "bg_001"
        
        retrieved = self.monitor.get_task("bg_001")
        assert retrieved is not None
        assert retrieved.tool == "sqlmap"
    
    def test_get_all_tasks(self):
        """Test getting all tasks"""
        for i in range(3):
            task = BackgroundTask(
                task_id=f"bg_{i:03d}",
                command_id=f"cmd_{i:03d}",
                command=f"command {i}",
                tool="test",
                target="localhost",
                started_at="2026-01-21T10:00:00",
                pid=12345 + i
            )
            self.monitor.add_task(task)
        
        tasks = self.monitor.get_all_tasks()
        
        assert len(tasks) == 3


# Run tests if executed directly
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
