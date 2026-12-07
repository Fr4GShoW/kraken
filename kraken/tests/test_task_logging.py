"""
Tests for the Task Logging System

Tests cover:
- LogConfig initialization
- TaskLogger creation
- Task start/end lifecycle
- Log entry creation
- Recent entries retrieval
- Statistics
- Query logs
- Edge cases

Target: 90%+ code coverage
"""

import unittest
import tempfile
import shutil
import os
import sys
import time

# Add parent directories to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.task_logging import (
    LogConfig,
    LogLevel,
    LogCategory,
    TaskStatus,
    TaskLogger,
    LogEntry,
    TaskLog,
    get_task_logger,
    log_info,
    log_error,
    log_success,
    start_task,
    end_task,
)


class TestLogConfig(unittest.TestCase):
    """Test LogConfig class"""

    def test_default_config(self):
        config = LogConfig()
        self.assertEqual(config.base_dir, "./logs")
        self.assertEqual(config.max_log_files, 100)
        self.assertGreater(config.max_log_file_size_mb, 0)
        self.assertTrue(config.enable_compression)

    def test_custom_config(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            config = LogConfig(
                base_dir=tmpdir,
                max_log_files=50,
                retention_days=7,
            )
            self.assertEqual(config.base_dir, tmpdir)
            self.assertEqual(config.max_log_files, 50)
            self.assertEqual(config.retention_days, 7)


class TestTaskLogger(unittest.TestCase):
    """Test TaskLogger functionality"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.config = LogConfig(base_dir=self.tmpdir)
        self.logger = TaskLogger(self.config)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_start_task(self):
        """Test starting a task"""
        task = self.logger.start_task("nmap_scan", target="10.0.0.1", tool="nmap")
        self.assertIsInstance(task, TaskLog)
        self.assertIn("task_", task.task_id)
        self.assertEqual(task.task_name, "nmap_scan")
        self.assertEqual(task.target, "10.0.0.1")
        self.assertEqual(task.tool, "nmap")
        self.assertEqual(task.status, TaskStatus.RUNNING.value)

    def test_end_task(self):
        """Test ending a task"""
        task = self.logger.start_task("test_task")
        result = self.logger.end_task(task.task_id)
        self.assertIsNotNone(result)
        self.assertEqual(result.status, TaskStatus.COMPLETED.value)
        self.assertIsNotNone(result.end_time)

    def test_end_task_with_status(self):
        """Test ending a task with custom status"""
        task = self.logger.start_task("test_task")
        result = self.logger.end_task(task.task_id, status=TaskStatus.FAILED)
        self.assertEqual(result.status, TaskStatus.FAILED.value)

    def test_end_nonexistent_task(self):
        """Test ending a non-existent task"""
        result = self.logger.end_task("nonexistent_task_id")
        self.assertIsNone(result)

    def test_log_entry(self):
        """Test creating a log entry"""
        entry = self.logger.log(
            LogLevel.INFO,
            "Test message",
            category=LogCategory.SYSTEM,
            tool="nmap",
            target="10.0.0.1"
        )
        self.assertIsInstance(entry, LogEntry)
        self.assertEqual(entry.message, "Test message")
        self.assertEqual(entry.tool, "nmap")
        self.assertEqual(entry.target, "10.0.0.1")

    def test_log_with_details(self):
        """Test log entry with details dict"""
        details = {"ports": [80, 443], "host": "target.com"}
        entry = self.logger.log(
            LogLevel.INFO,
            "Scan complete",
            details=details
        )
        self.assertEqual(entry.details, details)

    def test_log_with_task_id(self):
        """Test log entry associated with a task"""
        task = self.logger.start_task("test_task")
        entry = self.logger.log(
            LogLevel.INFO,
            "Task progress",
            task_id=task.task_id
        )
        self.assertEqual(entry.task_id, task.task_id)

    def test_get_recent_entries(self):
        """Test retrieving recent entries"""
        for i in range(5):
            self.logger.log(LogLevel.INFO, f"Message {i}")

        entries = self.logger.get_recent_entries(count=3)
        self.assertLessEqual(len(entries), 3)

    def test_get_recent_entries_empty(self):
        """Test recent entries when empty"""
        entries = self.logger.get_recent_entries()
        # May have entries from setUp, but should return a list
        self.assertIsInstance(entries, list)

    def test_get_statistics(self):
        """Test getting statistics"""
        self.logger.log(LogLevel.INFO, "Test message")
        task = self.logger.start_task("test")

        stats = self.logger.get_statistics()
        self.assertIsInstance(stats, dict)
        self.assertIn("active_tasks", stats)
        self.assertIn("buffer_size", stats)
        self.assertIn("log_directory", stats)
        self.assertGreaterEqual(stats["active_tasks"], 1)

    def test_get_task_log(self):
        """Test getting a specific task log"""
        task = self.logger.start_task("findable_task")
        retrieved = self.logger.get_task_log(task.task_id)
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.task_name, "findable_task")

    def test_get_task_log_nonexistent(self):
        """Test getting non-existent task log"""
        result = self.logger.get_task_log("fake_task_id")
        self.assertIsNone(result)

    def test_multiple_log_levels(self):
        """Test logging at different levels"""
        levels = [LogLevel.DEBUG, LogLevel.INFO, LogLevel.WARNING, LogLevel.ERROR, LogLevel.CRITICAL]
        for level in levels:
            entry = self.logger.log(level, f"Message at {level.value}")
            self.assertEqual(entry.level, level.value)

    def test_multiple_categories(self):
        """Test logging with different categories"""
        for cat in LogCategory:
            entry = self.logger.log(LogLevel.INFO, f"Cat: {cat.value}", category=cat)
            self.assertEqual(entry.category, cat.value)

    def test_task_duration_calculated(self):
        """Test that task duration is calculated on end"""
        task = self.logger.start_task("timed_task")
        time.sleep(0.1)  # Small delay
        result = self.logger.end_task(task.task_id)
        self.assertIsNotNone(result.total_duration)
        self.assertGreater(result.total_duration, 0)


class TestTaskLoggerPersistence(unittest.TestCase):
    """Test task log file persistence"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.config = LogConfig(base_dir=self.tmpdir)
        self.logger = TaskLogger(self.config)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_task_log_saved_to_file(self):
        """Test that ending a task saves it to disk"""
        task = self.logger.start_task("persistent_task")
        self.logger.end_task(task.task_id)

        task_file = os.path.join(self.tmpdir, "tasks", f"{task.task_id}.json")
        self.assertTrue(os.path.exists(task_file))

    def test_daily_log_created(self):
        """Test that daily log file is created"""
        self.logger.log(LogLevel.INFO, "Daily test")
        daily_dir = os.path.join(self.tmpdir, "daily")
        daily_files = os.listdir(daily_dir)
        self.assertGreater(len(daily_files), 0)

    def test_directory_structure(self):
        """Test that required directories are created"""
        self.assertTrue(os.path.isdir(os.path.join(self.tmpdir, "tasks")))
        self.assertTrue(os.path.isdir(os.path.join(self.tmpdir, "daily")))
        self.assertTrue(os.path.isdir(os.path.join(self.tmpdir, "archive")))


class TestGlobalLogFunctions(unittest.TestCase):
    """Test global convenience functions"""

    def test_log_info(self):
        """Test global log_info function"""
        entry = log_info("Test info message")
        self.assertIsInstance(entry, LogEntry)
        self.assertEqual(entry.level, LogLevel.INFO.value)

    def test_log_error(self):
        """Test global log_error function"""
        entry = log_error("Test error message")
        self.assertIsInstance(entry, LogEntry)
        self.assertEqual(entry.level, LogLevel.ERROR.value)

    def test_log_success(self):
        """Test global log_success function"""
        entry = log_success("Test success message")
        self.assertIsInstance(entry, LogEntry)
        self.assertEqual(entry.level, LogLevel.SUCCESS.value)

    def test_start_and_end_task_global(self):
        """Test global start_task and end_task"""
        task = start_task("global_test")
        self.assertIsInstance(task, TaskLog)
        result = end_task(task.task_id)
        self.assertIsNotNone(result)


class TestEdgeCases(unittest.TestCase):
    """Test edge cases"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.config = LogConfig(base_dir=self.tmpdir)
        self.logger = TaskLogger(self.config)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_empty_message(self):
        """Test logging empty message"""
        entry = self.logger.log(LogLevel.INFO, "")
        self.assertEqual(entry.message, "")

    def test_very_long_message(self):
        """Test logging very long message"""
        long_msg = "x" * 10000
        entry = self.logger.log(LogLevel.INFO, long_msg)
        self.assertEqual(entry.message, long_msg)

    def test_special_characters(self):
        """Test logging with special characters"""
        special = "Test <>&\"' \n\t\\r\\n 🔥"
        entry = self.logger.log(LogLevel.INFO, special)
        self.assertEqual(entry.message, special)

    def test_log_with_execution_time(self):
        """Test log entry with execution time"""
        entry = self.logger.log(
            LogLevel.INFO,
            "Completed",
            execution_time=42.5
        )
        self.assertEqual(entry.execution_time, 42.5)

    def test_multiple_tasks_simultaneously(self):
        """Test running multiple tasks at the same time"""
        tasks = []
        for i in range(5):
            task = self.logger.start_task(f"task_{i}")
            tasks.append(task)

        stats = self.logger.get_statistics()
        self.assertEqual(stats["active_tasks"], 5)

        for task in tasks:
            self.logger.end_task(task.task_id)

        stats = self.logger.get_statistics()
        self.assertEqual(stats["active_tasks"], 0)


if __name__ == '__main__':
    unittest.main()
