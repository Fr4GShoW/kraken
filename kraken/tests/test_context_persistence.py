"""
Tests for the Context Persistence System

Tests cover:
- ContextConfig initialization
- ContextStore save/load/delete
- CheckpointManager create/restore/prune
- ConversationMemory operations
- SessionManager lifecycle
- Concurrency safety
- Edge cases

Target: 90%+ code coverage
"""

import unittest
import tempfile
import shutil
import os
import sys
import time
import threading

# Add parent directories to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.context_persistence import (
    ContextConfig,
    ContextStore,
    CheckpointManager,
    ConversationMemory,
    SessionManager,
    SessionState,
    TaskCheckpoint,
    ConversationMessage,
    StateCompressor,
)


class TestContextConfig(unittest.TestCase):
    """Test ContextConfig class"""

    def test_default_config(self):
        config = ContextConfig()
        self.assertEqual(config.base_dir, "./sessions")
        self.assertEqual(config.max_checkpoints_per_task, 50)
        self.assertGreater(config.checkpoint_interval_seconds, 0)

    def test_custom_config(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            config = ContextConfig(
                base_dir=tmpdir,
                max_checkpoints_per_task=10,
                auto_save_interval=30,
            )
            self.assertEqual(config.base_dir, tmpdir)
            self.assertEqual(config.max_checkpoints_per_task, 10)
            self.assertEqual(config.auto_save_interval, 30)


class TestStateCompressor(unittest.TestCase):
    """Test StateCompressor utility"""

    def test_compress_and_decompress(self):
        data = {"key": "value", "nested": {"a": [1, 2, 3]}}
        compressed = StateCompressor.compress(data)
        self.assertIsInstance(compressed, bytes)
        decompressed = StateCompressor.decompress(compressed)
        self.assertEqual(decompressed, data)

    def test_calculate_size(self):
        data = {"large": "x" * 1000}
        size = StateCompressor.calculate_size_mb(data)
        self.assertGreater(size, 0)

    def test_hash_state(self):
        data = {"key": "value"}
        h = StateCompressor.hash_state(data)
        self.assertIsInstance(h, str)
        self.assertGreater(len(h), 0)

    def test_hash_consistent(self):
        data = {"key": "value"}
        h1 = StateCompressor.hash_state(data)
        h2 = StateCompressor.hash_state(data)
        self.assertEqual(h1, h2)


class TestTaskCheckpoint(unittest.TestCase):
    """Test TaskCheckpoint serialization"""

    def _make_checkpoint(self, **overrides):
        """Helper to create a valid TaskCheckpoint"""
        defaults = {
            "checkpoint_id": "cp_001",
            "task_id": "task_001",
            "task_name": "Test Task",
            "timestamp": "2026-01-01T00:00:00",
            "progress_percent": 50.0,
            "current_step": 5,
            "total_steps": 10,
            "state_data": {"progress": 50},
            "results_so_far": [],
            "pending_actions": [],
            "metadata": {},
        }
        defaults.update(overrides)
        return TaskCheckpoint(**defaults)

    def test_checkpoint_to_dict(self):
        cp = self._make_checkpoint()
        d = cp.to_dict()
        self.assertEqual(d["checkpoint_id"], "cp_001")
        self.assertEqual(d["task_id"], "task_001")
        self.assertEqual(d["state_data"]["progress"], 50)

    def test_checkpoint_from_dict(self):
        data = {
            "checkpoint_id": "cp_002",
            "task_id": "task_002",
            "task_name": "Test Task 2",
            "timestamp": "2026-01-01T12:00:00",
            "progress_percent": 30.0,
            "current_step": 3,
            "total_steps": 10,
            "state_data": {"step": 3},
            "results_so_far": [],
            "pending_actions": [],
            "metadata": {},
        }
        cp = TaskCheckpoint.from_dict(data)
        self.assertEqual(cp.checkpoint_id, "cp_002")
        self.assertEqual(cp.state_data["step"], 3)


class TestContextStore(unittest.TestCase):
    """Test ContextStore operations
    
    Note: ContextStore only auto-creates predefined subdirectories
    (sessions, checkpoints, conversations, findings, logs).
    Tests use these existing categories.
    """

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.config = ContextConfig(base_dir=self.tmpdir)
        self.store = ContextStore(self.config)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_save_and_load(self):
        # Use predefined category "sessions"
        data = {"key": "value", "number": 42}
        result = self.store.save("sessions", "test_key", data)
        self.assertTrue(result)
        loaded = self.store.load("sessions", "test_key")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["key"], "value")
        self.assertEqual(loaded["number"], 42)

    def test_load_nonexistent(self):
        loaded = self.store.load("sessions", "fake_key")
        self.assertIsNone(loaded)

    def test_delete(self):
        self.store.save("sessions", "del_key", {"data": "test"})
        result = self.store.delete("sessions", "del_key")
        self.assertTrue(result)
        # Create new store to avoid memory cache
        store2 = ContextStore(self.config)
        loaded = store2.load("sessions", "del_key")
        self.assertIsNone(loaded)

    def test_list_keys(self):
        self.store.save("findings", "key1", {"a": 1})
        self.store.save("findings", "key2", {"b": 2})
        keys = self.store.list_keys("findings")
        self.assertGreaterEqual(len(keys), 2)

    def test_save_with_compression(self):
        large_data = {"data": "x" * 10000}
        result = self.store.save("logs", "comp_key", large_data, compress=True)
        self.assertTrue(result)
        loaded = self.store.load("logs", "comp_key")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["data"], "x" * 10000)


class TestCheckpointManager(unittest.TestCase):
    """Test CheckpointManager operations"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.config = ContextConfig(base_dir=self.tmpdir, max_checkpoints_per_task=5)
        self.store = ContextStore(self.config)
        self.mgr = CheckpointManager(self.store, self.config)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_create_checkpoint(self):
        cp = self.mgr.create_checkpoint(
            task_id="task_001",
            task_name="Nmap Scan",
            current_step=1,
            total_steps=4,
            state_data={"progress": 25},
        )
        self.assertIsInstance(cp, TaskCheckpoint)
        self.assertEqual(cp.task_id, "task_001")
        self.assertEqual(cp.state_data["progress"], 25)

    def test_get_latest_checkpoint(self):
        self.mgr.create_checkpoint("task_002", "Scan", 1, 4, {"step": 1})
        time.sleep(0.01)
        self.mgr.create_checkpoint("task_002", "Scan", 2, 4, {"step": 2})

        latest = self.mgr.get_latest_checkpoint("task_002")
        self.assertIsNotNone(latest)
        self.assertEqual(latest.state_data["step"], 2)

    def test_get_all_checkpoints(self):
        for i in range(3):
            self.mgr.create_checkpoint("task_003", "Scan", i, 5, {"i": i})

        all_cps = self.mgr.get_all_checkpoints("task_003")
        self.assertGreaterEqual(len(all_cps), 3)

    def test_delete_task_checkpoints(self):
        self.mgr.create_checkpoint("task_del", "Del Task", 1, 2, {"x": 1})
        result = self.mgr.delete_task_checkpoints("task_del")
        self.assertTrue(result)
        remaining = self.mgr.get_all_checkpoints("task_del")
        self.assertEqual(len(remaining), 0)

    def test_checkpoint_pruning(self):
        """Test that checkpoints are pruned when exceeding max"""
        for i in range(10):
            self.mgr.create_checkpoint("task_prune", "Prune", i, 15, {"i": i})
            time.sleep(0.01)

        all_cps = self.mgr.get_all_checkpoints("task_prune")
        self.assertLessEqual(len(all_cps), self.config.max_checkpoints_per_task)


class TestConversationMemory(unittest.TestCase):
    """Test ConversationMemory operations"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.config = ContextConfig(base_dir=self.tmpdir, max_conversation_history=100)
        self.store = ContextStore(self.config)
        self.memory = ConversationMemory(self.store, "session_test", self.config)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_add_message(self):
        msg = self.memory.add_message(
            role="user",
            content="Hello, scan target.com"
        )
        self.assertIsInstance(msg, ConversationMessage)
        self.assertEqual(msg.role, "user")

    def test_get_recent_messages(self):
        for i in range(5):
            self.memory.add_message("user", f"Message {i}")

        recent = self.memory.get_recent_messages(count=3)
        self.assertLessEqual(len(recent), 3)

    def test_get_context_summary(self):
        self.memory.add_message("user", "Scan 10.0.0.1 with nmap")
        self.memory.add_message("assistant", "Running nmap scan...")
        summary = self.memory.get_context_summary()
        self.assertIsInstance(summary, str)

    def test_clear(self):
        self.memory.add_message("user", "Test message")
        self.memory.clear()
        recent = self.memory.get_recent_messages()
        self.assertEqual(len(recent), 0)

    def test_search_messages(self):
        self.memory.add_message("user", "Scan target.com with nmap")
        self.memory.add_message("user", "Run nuclei on target.com")
        results = self.memory.search_messages("nmap")
        self.assertGreaterEqual(len(results), 1)


class TestSessionManager(unittest.TestCase):
    """Test SessionManager lifecycle"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.config = ContextConfig(base_dir=self.tmpdir)
        self.mgr = SessionManager(self.config)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_create_session(self):
        session = self.mgr.create_session(target="10.0.0.1")
        self.assertIsInstance(session, SessionState)
        self.assertIsNotNone(session.session_id)

    def test_current_session(self):
        self.mgr.create_session(target="10.0.0.1")
        current = self.mgr.current_session  # property
        self.assertIsNotNone(current)

    def test_load_session(self):
        session = self.mgr.create_session(target="10.0.0.1")
        loaded = self.mgr.load_session(session.session_id)
        self.assertIsNotNone(loaded)

    def test_load_nonexistent_session(self):
        result = self.mgr.load_session("nonexistent_session_id")
        self.assertIsNone(result)

    def test_update_session(self):
        self.mgr.create_session(target="10.0.0.1")
        result = self.mgr.update_session(current_phase="scanning")
        self.assertTrue(result)

    def test_add_finding(self):
        self.mgr.create_session(target="10.0.0.1")
        finding = {
            "type": "vulnerability",
            "severity": "high",
            "title": "SQL Injection",
            "description": "Found SQL injection"
        }
        result = self.mgr.add_finding(finding)
        self.assertTrue(result)

    def test_add_tool_execution(self):
        self.mgr.create_session(target="10.0.0.1")
        result = self.mgr.add_tool_execution("nmap", {"ports": [80, 443]})
        self.assertTrue(result)

    def test_checkpoints_property(self):
        self.mgr.create_session(target="10.0.0.1")
        cp_mgr = self.mgr.checkpoints  # property
        self.assertIsNotNone(cp_mgr)

    def test_conversation_property(self):
        self.mgr.create_session(target="10.0.0.1")
        conv = self.mgr.conversation  # property
        self.assertIsNotNone(conv)

    def test_operations_without_session(self):
        """Test operations fail gracefully without active session"""
        result = self.mgr.update_session(current_phase="recon")
        self.assertFalse(result)


class TestConcurrency(unittest.TestCase):
    """Test thread safety"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.config = ContextConfig(base_dir=self.tmpdir)
        self.store = ContextStore(self.config)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_concurrent_saves(self):
        """Test concurrent save operations using predefined category"""
        errors = []

        def save_data(i):
            try:
                self.store.save("sessions", f"concurrent_{i}", {"index": i})
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=save_data, args=(i,)) for i in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(len(errors), 0)


class TestEdgeCases(unittest.TestCase):
    """Test edge cases"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.config = ContextConfig(base_dir=self.tmpdir)
        self.store = ContextStore(self.config)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_large_data(self):
        """Test saving large data"""
        large = {"data": "x" * 100000}
        result = self.store.save("logs", "big_key", large)
        self.assertTrue(result)
        loaded = self.store.load("logs", "big_key")
        self.assertEqual(len(loaded["data"]), 100000)

    def test_special_characters_in_data(self):
        """Test data with special characters"""
        data = {"msg": "Hello <>&\"' 🔥 \n\t"}
        self.store.save("sessions", "special_chars", data)
        loaded = self.store.load("sessions", "special_chars")
        self.assertEqual(loaded["msg"], data["msg"])

    def test_empty_data(self):
        """Test saving empty data"""
        self.store.save("sessions", "empty_key", {})
        loaded = self.store.load("sessions", "empty_key")
        self.assertEqual(loaded, {})


if __name__ == '__main__':
    unittest.main()
