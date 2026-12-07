#!/usr/bin/env python3
"""
Tests for the Persistent Memory System

Tests cover:
- Credential encryption
- Credential management
- Requirement tracking
- Clarification collection
- Memory storage and recall
- PersistentMemoryEngine integration
"""

import pytest
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.persistent_memory import (
    PersistentMemoryEngine,
    PersistentMemoryConfig,
    CredentialManager,
    CredentialEncryption,
    CredentialType,
    RequirementTracker,
    RequirementType,
    RequirementPriority,
    ClarificationCollector,
    ClarificationStatus,
    MemoryStore,
    MemoryImportance,
    StoredCredential,
    UserRequirement,
    Clarification,
    Memory,
    init_memory_engine
)


class TestCredentialEncryption:
    """Tests for credential encryption"""

    def test_encrypt_decrypt(self):
        enc = CredentialEncryption()
        plaintext = "my_secret_password"
        encrypted = enc.encrypt(plaintext)
        decrypted = enc.decrypt(encrypted)
        assert encrypted != plaintext
        assert decrypted == plaintext

    def test_empty_string(self):
        enc = CredentialEncryption()
        assert enc.encrypt("") == ""
        assert enc.decrypt("") == ""

    def test_with_custom_key(self):
        import base64, hashlib; custom_key = base64.urlsafe_b64encode(hashlib.sha256(b"my_custom_key").digest()); enc1 = CredentialEncryption(custom_key)
        enc2 = CredentialEncryption(custom_key)
        plaintext = "test_data"
        encrypted = enc1.encrypt(plaintext)
        decrypted = enc2.decrypt(encrypted)
        assert decrypted == plaintext

    def test_special_characters(self):
        enc = CredentialEncryption()
        special = "p@$$w0rd!#%^&*()"
        encrypted = enc.encrypt(special)
        assert enc.decrypt(encrypted) == special

    def test_long_string(self):
        enc = CredentialEncryption()
        long_str = "x" * 10000
        encrypted = enc.encrypt(long_str)
        assert enc.decrypt(encrypted) == long_str


class TestCredentialManager:
    """Tests for credential management"""

    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        self.base_dir = tmp_path / "memory"
        self.base_dir.mkdir(parents=True)
        self.encryption = CredentialEncryption()
        self.manager = CredentialManager(self.base_dir, self.encryption)

    def test_store_credential(self):
        cred = self.manager.store_credential(
            resource="test.example.com",
            credential_type=CredentialType.PASSWORD,
            username="admin",
            password="secret123",
            description="Test server"
        )
        assert cred.credential_id.startswith("cred_")
        assert cred.resource == "test.example.com"
        assert cred.username == "admin"

    def test_get_credentials(self):
        self.manager.store_credential(
            resource="server1.example.com",
            credential_type=CredentialType.PASSWORD,
            username="user1",
            password="pass1"
        )
        creds = self.manager.get_credentials_for_resource(
            "server1.example.com", include_secrets=True
        )
        assert len(creds) == 1
        assert creds[0]["username"] == "user1"
        assert creds[0]["password"] == "pass1"

    def test_partial_match(self):
        self.manager.store_credential(
            resource="database.internal.example.com",
            credential_type=CredentialType.PASSWORD,
            username="dbuser",
            password="dbpass"
        )
        creds = self.manager.get_credentials_for_resource("internal.example.com")
        assert len(creds) == 1

    def test_list_credentials(self):
        self.manager.store_credential("res1", CredentialType.PASSWORD, username="u1")
        self.manager.store_credential("res2", CredentialType.API_KEY, api_key="key123")
        creds = self.manager.list_all_credentials()
        assert len(creds) == 2

    def test_store_api_key(self):
        cred = self.manager.store_credential(
            resource="api.example.com",
            credential_type=CredentialType.API_KEY,
            api_key="abc123xyz"
        )
        assert cred.credential_id.startswith("cred_")

    def test_no_match(self):
        self.manager.store_credential("server.com", CredentialType.PASSWORD, username="u")
        creds = self.manager.get_credentials_for_resource("totally_different.com")
        assert len(creds) == 0


class TestRequirementTracker:
    """Tests for requirement tracking"""

    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        self.base_dir = tmp_path / "memory"
        self.base_dir.mkdir(parents=True)
        self.tracker = RequirementTracker(self.base_dir)

    def test_add_requirement(self):
        req = self.tracker.add_requirement(
            title="Multi-language support",
            description="Support multiple languages",
            requirement_type="functional",
            priority="high"
        )
        assert req.requirement_id.startswith("req_")
        assert req.title == "Multi-language support"
        assert req.requirement_type == "functional"
        assert req.priority == "high"

    def test_get_active_requirements(self):
        self.tracker.add_requirement("Req 1", "First requirement")
        self.tracker.add_requirement("Req 2", "Second requirement")
        active = self.tracker.get_active_requirements()
        assert len(active) == 2

    def test_mark_completed(self):
        req = self.tracker.add_requirement("Test req", "Test description")
        self.tracker.mark_completed(req.requirement_id, notes="Done")
        completed = self.tracker.requirements[req.requirement_id]
        assert completed.status == "completed"

    def test_requirement_persistence(self):
        """Test requirements persist to disk"""
        self.tracker.add_requirement("Persistent", "Should persist")
        # Create a new tracker pointing to same dir
        tracker2 = RequirementTracker(self.base_dir)
        active = tracker2.get_active_requirements()
        assert len(active) == 1
        assert active[0].title == "Persistent"


class TestClarificationCollector:
    """Tests for clarification collection"""

    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        self.base_dir = tmp_path / "memory"
        self.base_dir.mkdir(parents=True)
        self.collector = ClarificationCollector(self.base_dir)

    def test_add_clarification(self):
        clr = self.collector.add_clarification(
            question="Which database to use?",
            options=["PostgreSQL", "MySQL"],
            default_answer="PostgreSQL"
        )
        assert clr.clarification_id.startswith("clr_")
        assert clr.question == "Which database to use?"

    def test_get_pending(self):
        self.collector.add_clarification("Question 1")
        self.collector.add_clarification("Question 2")
        pending = self.collector.get_pending()
        assert len(pending) == 2

    def test_answer_clarification(self):
        clr = self.collector.add_clarification(
            "What color?", options=["Red", "Blue"]
        )
        self.collector.answer_clarification(clr.clarification_id, "Blue")
        answered = self.collector.clarifications[clr.clarification_id]
        assert answered.answer == "Blue"

    def test_has_pending(self):
        assert not self.collector.has_pending()
        self.collector.add_clarification("Test?")
        assert self.collector.has_pending()

    def test_clarification_persistence(self):
        """Test clarifications persist to disk"""
        self.collector.add_clarification("Persistent question?")
        collector2 = ClarificationCollector(self.base_dir)
        assert collector2.has_pending()


class TestMemoryStore:
    """Tests for memory storage"""

    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        self.base_dir = tmp_path / "memory"
        self.base_dir.mkdir(parents=True)
        self.store = MemoryStore(self.base_dir)

    def test_remember(self):
        mem = self.store.remember(
            key="user_pref",
            value="User prefers Python",
            category="preference"
        )
        assert mem.memory_id.startswith("mem_")
        assert mem.value == "User prefers Python"

    def test_recall(self):
        self.store.remember("pref1", "Python is preferred", category="tech")
        self.store.remember("pref2", "JavaScript is avoided", category="tech")
        results = self.store.recall("Python")
        assert len(results) >= 1

    def test_forget(self):
        mem = self.store.remember("temp", "Temporary info")
        self.store.forget("temp")
        assert "temp" not in self.store.memories or len(self.store.recall("Temporary")) == 0

    def test_memory_persistence(self):
        """Test memories persist to disk"""
        self.store.remember("persist_key", "Persistent value", category="test")
        store2 = MemoryStore(self.base_dir)
        results = store2.recall("Persistent")
        assert len(results) >= 1


class TestPersistentMemoryEngine:
    """Tests for the main engine"""

    @pytest.fixture(autouse=True)
    def setup(self, tmp_path):
        self.config = PersistentMemoryConfig(base_dir=str(tmp_path / "memory"))
        self.engine = PersistentMemoryEngine(self.config)

    def test_engine_initializes(self):
        assert self.engine.credentials is not None
        assert self.engine.requirements is not None
        assert self.engine.clarifications is not None
        assert self.engine.memories is not None

    def test_store_and_get_credential(self):
        self.engine.credentials.store_credential(
            resource="api.example.com",
            credential_type=CredentialType.API_KEY,
            api_key="abc123"
        )
        creds = self.engine.credentials.get_credentials_for_resource(
            "api.example.com", include_secrets=True
        )
        assert len(creds) == 1
        assert creds[0]["api_key"] == "abc123"

    def test_full_context(self):
        self.engine.credentials.store_credential(
            "res1", CredentialType.PASSWORD, username="u1"
        )
        self.engine.requirements.add_requirement("Req 1", "Description 1")
        self.engine.clarifications.add_clarification("Q1?")
        self.engine.memories.remember("key1", "Value 1")

        context = self.engine.get_full_context()
        assert context["credentials_count"] == 1
        assert len(context["active_requirements"]) == 1
        assert len(context["pending_clarifications"]) == 1

    def test_init_memory_engine(self):
        engine = init_memory_engine(self.config)
        assert engine is not None
        assert isinstance(engine, PersistentMemoryEngine)


class TestEnumValues:
    """Test that added enums have correct values"""

    def test_requirement_type_values(self):
        assert RequirementType.FUNCTIONAL.value == "functional"
        assert RequirementType.NON_FUNCTIONAL.value == "non_functional"
        assert RequirementType.CONSTRAINT.value == "constraint"
        assert RequirementType.PREFERENCE.value == "preference"

    def test_requirement_priority_values(self):
        assert RequirementPriority.CRITICAL.value == "critical"
        assert RequirementPriority.HIGH.value == "high"
        assert RequirementPriority.MEDIUM.value == "medium"
        assert RequirementPriority.LOW.value == "low"

    def test_credential_type_values(self):
        assert CredentialType.PASSWORD.value == "password"
        assert CredentialType.API_KEY.value == "api_key"
        assert CredentialType.TOKEN.value == "token"

    def test_memory_importance_values(self):
        assert MemoryImportance.CRITICAL.value == "critical"
        assert MemoryImportance.HIGH.value == "high"
        assert MemoryImportance.NORMAL.value == "normal"
        assert MemoryImportance.LOW.value == "low"

    def test_user_requirement_alias(self):
        """Test UserRequirement is an alias for Requirement"""
        from core.persistent_memory import Requirement
        assert UserRequirement is Requirement


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
