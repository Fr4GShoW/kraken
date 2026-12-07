#!/usr/bin/env python3
"""
Kraken AI Persistent Memory Engine - v4.6.1 "VoidSpectre"

Provides persistent memory capabilities including:
- Encrypted credential storage
- Requirement tracking with PROPER content storage
- Clarification collection
- General memory store

FIXES in v4.6.1 "VoidSpectre":
- RequirementTracker now properly stores title and description
- Added validation for empty content
- Improved search functionality

Author: Kraken AI Team
Version: 4.6.1
"""

import json
import logging
import os
import uuid
from datetime import datetime
from dataclasses import dataclass, field, asdict, fields
from typing import Dict, Any, Optional, List
from pathlib import Path
from enum import Enum
from cryptography.fernet import Fernet
import base64
import hashlib

logger = logging.getLogger(__name__)


# ============================================================================
# CONFIGURATION
# ============================================================================

@dataclass
class PersistentMemoryConfig:
    """Configuration for persistent memory system"""
    base_dir: str = "./memory"
    encrypt_credentials: bool = True
    auto_save_interval: int = 30
    max_memories: int = 10000
    max_credentials: int = 1000
    max_requirements: int = 1000


# ============================================================================
# CREDENTIAL TYPES
# ============================================================================

class CredentialType(Enum):
    PASSWORD = "password"
    API_KEY = "api_key"
    TOKEN = "token"
    SSH_KEY = "ssh_key"
    CERTIFICATE = "certificate"
    CUSTOM = "custom"



class RequirementType(Enum):
    FUNCTIONAL = "functional"
    NON_FUNCTIONAL = "non_functional"
    CONSTRAINT = "constraint"
    PREFERENCE = "preference"


class RequirementPriority(Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ClarificationStatus(Enum):
    PENDING = "pending"
    ANSWERED = "answered"
    EXPIRED = "expired"


class MemoryImportance(Enum):
    CRITICAL = "critical"
    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"

# ============================================================================
# DATA CLASSES
# ============================================================================

@dataclass
class StoredCredential:
    """Represents a stored credential"""
    credential_id: str
    resource: str
    credential_type: str
    username: Optional[str]
    encrypted_password: Optional[str]
    encrypted_api_key: Optional[str]
    encrypted_token: Optional[str]
    description: str
    tags: List[str]
    created_at: str
    updated_at: str
    
    def to_dict(self, include_encrypted: bool = False) -> Dict[str, Any]:
        data = {
            "credential_id": self.credential_id,
            "resource": self.resource,
            "credential_type": self.credential_type,
            "username": self.username,
            "description": self.description,
            "tags": self.tags,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }
        if include_encrypted:
            data["encrypted_password"] = self.encrypted_password
            data["encrypted_api_key"] = self.encrypted_api_key
            data["encrypted_token"] = self.encrypted_token
        return data


@dataclass
class Requirement:
    """Represents a tracked requirement - FIXED in v4.6.1"""
    requirement_id: str
    title: str  # REQUIRED - short title
    description: str  # REQUIRED - detailed description
    priority: str  # critical, high, medium, low
    requirement_type: str  # functional, non_functional, constraint, preference
    status: str  # active, completed, cancelled
    tags: List[str]
    created_at: str
    completed_at: Optional[str]
    completion_notes: str
    context: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "requirement_id": self.requirement_id,
            "title": self.title,
            "description": self.description,
            "priority": self.priority,
            "requirement_type": self.requirement_type,
            "status": self.status,
            "tags": self.tags,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
            "completion_notes": self.completion_notes,
            "context": self.context
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Requirement':
        return cls(
            requirement_id=data.get("requirement_id", ""),
            title=data.get("title", ""),
            description=data.get("description", ""),
            priority=data.get("priority", "medium"),
            requirement_type=data.get("requirement_type", "functional"),
            status=data.get("status", "active"),
            tags=data.get("tags", []),
            created_at=data.get("created_at", ""),
            completed_at=data.get("completed_at"),
            completion_notes=data.get("completion_notes", ""),
            context=data.get("context", {})
        )


@dataclass
class Clarification:
    """Represents a clarification question"""
    clarification_id: str
    question: str
    context: str
    options: List[str]
    priority: str
    default_answer: Optional[str]
    answer: Optional[str]
    status: str  # pending, answered, skipped
    created_at: str
    answered_at: Optional[str]
    # Additional fields for compatibility
    category: str = "general"
    related_task: Optional[str] = None
    related_requirements: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Clarification":
        # Filter only known fields to avoid errors
        known_fields = {f.name for f in fields(cls)}
        filtered_data = {k: v for k, v in data.items() if k in known_fields}
        return cls(**filtered_data)


@dataclass
class Memory:
    """Represents a stored memory"""
    memory_id: str
    key: str
    value: str
    category: str
    tags: List[str]
    created_at: str
    updated_at: str
    access_count: int
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ============================================================================
# CREDENTIAL ENCRYPTION
# ============================================================================

class CredentialEncryption:
    """Handles encryption/decryption of credentials"""
    
    def __init__(self, key: Optional[bytes] = None):
        if key:
            self.key = key
        else:
            # Generate key from machine-specific data
            machine_id = self._get_machine_id()
            self.key = base64.urlsafe_b64encode(
                hashlib.sha256(machine_id.encode()).digest()
            )
        self.fernet = Fernet(self.key)
    
    def _get_machine_id(self) -> str:
        """Get a machine-specific identifier for key generation"""
        import socket
        # os.getuid() does not exist on Windows; keep the uid on POSIX so
        # existing encrypted stores stay readable.
        if hasattr(os, "getuid"):
            return f"kraken-{socket.gethostname()}-{os.getuid()}"
        import getpass
        return f"kraken-{socket.gethostname()}-{getpass.getuser()}"
    
    def encrypt(self, plaintext: str) -> str:
        """Encrypt a string"""
        if not plaintext:
            return ""
        return self.fernet.encrypt(plaintext.encode()).decode()
    
    def decrypt(self, ciphertext: str) -> str:
        """Decrypt a string"""
        if not ciphertext:
            return ""
        return self.fernet.decrypt(ciphertext.encode()).decode()


# ============================================================================
# CREDENTIAL MANAGER
# ============================================================================

class CredentialManager:
    """Manages encrypted credential storage"""
    
    def __init__(self, base_dir: Path, encryption: CredentialEncryption):
        self.base_dir = base_dir
        self.encryption = encryption
        self.credentials: Dict[str, StoredCredential] = {}
        self._load()
    
    def _get_file_path(self) -> Path:
        return self.base_dir / "credentials.json"
    
    def _load(self):
        """Load credentials from disk"""
        path = self._get_file_path()
        if path.exists():
            try:
                with open(path, 'r') as f:
                    data = json.load(f)
                for cred_data in data.get("credentials", []):
                    cred = StoredCredential(
                        credential_id=cred_data.get("credential_id"),
                        resource=cred_data.get("resource"),
                        credential_type=cred_data.get("credential_type"),
                        username=cred_data.get("username"),
                        encrypted_password=cred_data.get("encrypted_password"),
                        encrypted_api_key=cred_data.get("encrypted_api_key"),
                        encrypted_token=cred_data.get("encrypted_token"),
                        description=cred_data.get("description", ""),
                        tags=cred_data.get("tags", []),
                        created_at=cred_data.get("created_at"),
                        updated_at=cred_data.get("updated_at")
                    )
                    self.credentials[cred.credential_id] = cred
                logger.info(f"🔐 Loaded {len(self.credentials)} credentials")
            except Exception as e:
                logger.error(f"Failed to load credentials: {e}")
    
    def _save(self):
        """Save credentials to disk"""
        path = self._get_file_path()
        data = {
            "credentials": [c.to_dict(include_encrypted=True) for c in self.credentials.values()]
        }
        with open(path, 'w') as f:
            json.dump(data, f, indent=2)
    
    def store_credential(
        self,
        resource: str,
        credential_type: CredentialType,
        username: Optional[str] = None,
        password: Optional[str] = None,
        api_key: Optional[str] = None,
        token: Optional[str] = None,
        description: str = "",
        tags: List[str] = None
    ) -> StoredCredential:
        """Store a new credential"""
        now = datetime.now().isoformat()
        cred = StoredCredential(
            credential_id=f"cred_{uuid.uuid4().hex[:12]}",
            resource=resource,
            credential_type=credential_type.value if isinstance(credential_type, CredentialType) else credential_type,
            username=username,
            encrypted_password=self.encryption.encrypt(password) if password else None,
            encrypted_api_key=self.encryption.encrypt(api_key) if api_key else None,
            encrypted_token=self.encryption.encrypt(token) if token else None,
            description=description,
            tags=tags or [],
            created_at=now,
            updated_at=now
        )
        self.credentials[cred.credential_id] = cred
        self._save()
        logger.info(f"🔐 Stored credential for: {resource}")
        return cred
    
    def get_credentials_for_resource(self, resource: str, include_secrets: bool = False) -> List[Dict[str, Any]]:
        """Get credentials for a resource"""
        results = []
        for cred in self.credentials.values():
            if resource.lower() in cred.resource.lower():
                data = cred.to_dict()
                if include_secrets:
                    if cred.encrypted_password:
                        data["password"] = self.encryption.decrypt(cred.encrypted_password)
                    if cred.encrypted_api_key:
                        data["api_key"] = self.encryption.decrypt(cred.encrypted_api_key)
                    if cred.encrypted_token:
                        data["token"] = self.encryption.decrypt(cred.encrypted_token)
                results.append(data)
        return results
    
    def list_credentials(self, include_secrets: bool = False) -> List[Dict[str, Any]]:
        """Alias for list_all_credentials"""
        return self.list_all_credentials(include_secrets)

    def list_all_credentials(self, include_secrets: bool = False) -> List[Dict[str, Any]]:
        """List all credentials"""
        return [c.to_dict(include_encrypted=include_secrets) for c in self.credentials.values()]
    
    def search_credentials(self, query: str) -> List[Dict[str, Any]]:
        """Search credentials by resource, description, or tags"""
        results = []
        query_lower = query.lower()
        for cred in self.credentials.values():
            if (query_lower in cred.resource.lower() or
                query_lower in cred.description.lower() or
                any(query_lower in tag.lower() for tag in cred.tags)):
                results.append(cred.to_dict())
        return results


    
    def has_credentials_for(self, resource: str) -> bool:
        """Check if we have any credentials for a resource.
        
        Use this BEFORE asking the user for credentials - check memory first!
        
        Args:
            resource: The resource to check (domain, IP, service name)
            
        Returns:
            bool: True if credentials exist, False otherwise
        """
        for cred in self.credentials.values():
            if resource.lower() in cred.resource.lower():
                return True
        return False
    
    def auto_get_credentials(self, resource: str) -> Dict[str, Any]:
        """Automatically retrieve credentials for a resource with decrypted secrets.
        
        This is the PRIMARY method the AI should use when it needs credentials:
        1. Call this method with the target resource
        2. If result has credentials, USE THEM - don't ask the user
        3. If no credentials found, THEN ask the user
        
        Args:
            resource: The resource to get credentials for
            
        Returns:
            dict with:
                - found: bool - whether credentials were found
                - credentials: list of credential dicts with decrypted secrets
                - message: helpful message for the AI
        """
        creds = self.get_credentials_for_resource(resource, include_secrets=True)
        
        if creds:
            return {
                "found": True,
                "count": len(creds),
                "credentials": creds,
                "message": f"Found {len(creds)} credential(s) for '{resource}'. Use these - do NOT ask the user for credentials."
            }
        else:
            # Try fuzzy matching
            all_resources = list(set(c.resource for c in self.credentials.values()))
            suggestions = [r for r in all_resources if any(
                part in r.lower() for part in resource.lower().split('.')
            )]
            
            return {
                "found": False,
                "count": 0,
                "credentials": [],
                "message": f"No credentials found for '{resource}'. Ask the user for credentials.",
                "similar_resources": suggestions[:5] if suggestions else []
            }
    
    def delete_credential(self, credential_id: str) -> bool:
        """Delete a stored credential by ID"""
        if credential_id in self.credentials:
            del self.credentials[credential_id]
            self._save()
            logger.info(f"🗑️ Deleted credential: {credential_id}")
            return True
        return False

    def get_all_decrypted(self) -> List[Dict[str, Any]]:
        """Get all credentials with secrets decrypted.
        
        Use for generating context summaries.
        """
        results = []
        for cred in self.credentials.values():
            data = cred.to_dict()
            if cred.encrypted_password:
                data["password"] = self.encryption.decrypt(cred.encrypted_password)
            if cred.encrypted_api_key:
                data["api_key"] = self.encryption.decrypt(cred.encrypted_api_key)
            if cred.encrypted_token:
                data["token"] = self.encryption.decrypt(cred.encrypted_token)
            results.append(data)
        return results



# ============================================================================
# REQUIREMENT TRACKER - FIXED in v4.6.1
# ============================================================================

class RequirementTracker:
    """Tracks requirements and tasks - FIXED to properly store content"""
    
    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.requirements: Dict[str, Requirement] = {}
        self._load()
    
    def _get_file_path(self) -> Path:
        return self.base_dir / "requirements.json"
    
    def _load(self):
        """Load requirements from disk"""
        path = self._get_file_path()
        if path.exists():
            try:
                with open(path, 'r') as f:
                    data = json.load(f)
                for req_data in data.get("requirements", []):
                    req = Requirement.from_dict(req_data)
                    self.requirements[req.requirement_id] = req
                logger.info(f"📋 Loaded {len(self.requirements)} requirements")
            except Exception as e:
                logger.error(f"Failed to load requirements: {e}")
    
    def _save(self):
        """Save requirements to disk"""
        path = self._get_file_path()
        data = {
            "requirements": [r.to_dict() for r in self.requirements.values()]
        }
        with open(path, 'w') as f:
            json.dump(data, f, indent=2)
    
    def add_requirement(
        self,
        title: str,
        description: str,
        priority: str = "medium",
        requirement_type: str = "functional",
        tags: List[str] = None,
        context: Dict[str, Any] = None
    ) -> Requirement:
        """
        Add a new requirement - FIXED to properly store title and description
        
        Args:
            title: Short title (REQUIRED)
            description: Detailed description (REQUIRED)
            priority: critical, high, medium, low
            requirement_type: functional, non_functional, constraint, preference
            tags: List of tags
            context: Additional context
        """
        # VALIDATION - ensure we have actual content
        if not title or not title.strip():
            raise ValueError("Requirement title is required and cannot be empty")
        
        title = title.strip()
        description = description.strip() if description else title
        
        now = datetime.now().isoformat()
        req = Requirement(
            requirement_id=f"req_{uuid.uuid4().hex[:12]}",
            title=title,
            description=description,
            priority=priority,
            requirement_type=requirement_type,
            status="active",
            tags=tags or [],
            created_at=now,
            completed_at=None,
            completion_notes="",
            context=context or {}
        )
        self.requirements[req.requirement_id] = req
        self._save()
        logger.info(f"📋 Added requirement: {title[:50]}...")
        return req
    
    def get_active_requirements(self) -> List[Requirement]:
        """Get all active requirements"""
        return [r for r in self.requirements.values() if r.status == "active"]
    
    def get_by_priority(self, priority: str) -> List[Requirement]:
        """Get requirements by priority"""
        return [r for r in self.requirements.values() 
                if r.priority == priority and r.status == "active"]
    
    def mark_completed(self, requirement_id: str, notes: str = "") -> Optional[Requirement]:
        """Mark a requirement as completed"""
        if requirement_id not in self.requirements:
            return None
        req = self.requirements[requirement_id]
        req.status = "completed"
        req.completed_at = datetime.now().isoformat()
        req.completion_notes = notes
        self._save()
        return req
    
    def update_requirement(self, requirement_id: str, **kwargs) -> bool:
        """Update a requirement's fields"""
        if requirement_id not in self.requirements:
            return False
        req = self.requirements[requirement_id]
        for key, value in kwargs.items():
            if hasattr(req, key):
                setattr(req, key, value)
        self._save()
        logger.info(f"📝 Updated requirement: {requirement_id}")
        return True

    def search_requirements(self, query: str) -> List[Requirement]:
        """Search requirements by title, description, or tags"""
        results = []
        query_lower = query.lower()
        for req in self.requirements.values():
            if (query_lower in req.title.lower() or
                query_lower in req.description.lower() or
                any(query_lower in tag.lower() for tag in req.tags)):
                results.append(req)
        return results
    
    def get_all_requirements(self) -> List[Requirement]:
        """Get all requirements"""
        return list(self.requirements.values())


# ============================================================================
# CLARIFICATION COLLECTOR
# ============================================================================

class ClarificationCollector:
    """Collects and manages clarification questions"""
    
    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.clarifications: Dict[str, Clarification] = {}
        self._pending_queue: List[str] = []
        self._load()
    
    def _get_file_path(self) -> Path:
        return self.base_dir / "clarifications.json"
    
    def _load(self):
        """Load clarifications from disk"""
        path = self._get_file_path()
        if path.exists():
            try:
                with open(path, 'r') as f:
                    data = json.load(f)
                for clar_data in data.get("clarifications", []):
                    clar = Clarification.from_dict(clar_data)
                    self.clarifications[clar.clarification_id] = clar
                    if clar.status == "pending":
                        self._pending_queue.append(clar.clarification_id)
                logger.info(f"❓ Loaded {len(self.clarifications)} clarifications ({len(self._pending_queue)} pending)")
            except Exception as e:
                logger.error(f"Failed to load clarifications: {e}")
    
    def _save(self):
        """Save clarifications to disk"""
        path = self._get_file_path()
        data = {
            "clarifications": [c.to_dict() for c in self.clarifications.values()]
        }
        with open(path, 'w') as f:
            json.dump(data, f, indent=2)
    
    def add_clarification(
        self,
        question: str,
        context: str = "",
        options: List[str] = None,
        priority: str = "medium",
        default_answer: Optional[str] = None
    ) -> Clarification:
        """Add a new clarification question"""
        now = datetime.now().isoformat()
        clar = Clarification(
            clarification_id=f"clr_{uuid.uuid4().hex[:12]}",
            question=question,
            context=context,
            options=options or [],
            priority=priority,
            default_answer=default_answer,
            answer=None,
            status="pending",
            created_at=now,
            answered_at=None
        )
        self.clarifications[clar.clarification_id] = clar
        self._pending_queue.append(clar.clarification_id)
        self._save()
        return clar
    
    def get_pending(self) -> List[Clarification]:
        """Get all pending clarifications"""
        return [self.clarifications[cid] for cid in self._pending_queue 
                if cid in self.clarifications]
    
    def answer_clarification(self, clarification_id: str, answer: str) -> Optional[Clarification]:
        """Record an answer to a clarification"""
        if clarification_id not in self.clarifications:
            return None
        clar = self.clarifications[clarification_id]
        clar.answer = answer
        clar.status = "answered"
        clar.answered_at = datetime.now().isoformat()
        if clarification_id in self._pending_queue:
            self._pending_queue.remove(clarification_id)
        self._save()
        return clar
    
    def has_pending(self) -> bool:
        """Check if there are pending clarifications"""
        return len(self._pending_queue) > 0

    def get_all_clarifications(self) -> List[Dict]:
        """Get all clarifications as dicts"""
        return [c.to_dict() for c in self.clarifications.values()]


# ============================================================================
# MEMORY STORE
# ============================================================================

class MemoryStore:
    """General-purpose memory storage"""
    
    def __init__(self, base_dir: Path):
        self.base_dir = base_dir
        self.memories: Dict[str, Memory] = {}
        self._load()
    
    def _get_file_path(self) -> Path:
        return self.base_dir / "memories.json"
    
    def _load(self):
        """Load memories from disk"""
        path = self._get_file_path()
        if path.exists():
            try:
                with open(path, 'r') as f:
                    data = json.load(f)
                for mem_data in data.get("memories", []):
                    mem = Memory(**mem_data)
                    self.memories[mem.key] = mem
                logger.info(f"🧠 Loaded {len(self.memories)} memories")
            except Exception as e:
                logger.error(f"Failed to load memories: {e}")
    
    def _save(self):
        """Save memories to disk"""
        path = self._get_file_path()
        data = {
            "memories": [m.to_dict() for m in self.memories.values()]
        }
        with open(path, 'w') as f:
            json.dump(data, f, indent=2)
    
    def remember(self, key: str, value: str, category: str = "general", tags: List[str] = None) -> Memory:
        """Store a memory"""
        now = datetime.now().isoformat()
        
        if key in self.memories:
            # Update existing
            mem = self.memories[key]
            mem.value = value
            mem.category = category
            mem.tags = tags or []
            mem.updated_at = now
            mem.access_count += 1
        else:
            # Create new
            mem = Memory(
                memory_id=f"mem_{uuid.uuid4().hex[:12]}",
                key=key,
                value=value,
                category=category,
                tags=tags or [],
                created_at=now,
                updated_at=now,
                access_count=0
            )
            self.memories[key] = mem
        
        self._save()
        return mem
    
    def recall(self, query: str, category: str = "") -> List[Memory]:
        """Recall memories matching a query"""
        results = []
        query_lower = query.lower()
        
        for mem in self.memories.values():
            if category and mem.category != category:
                continue
            if (query_lower in mem.key.lower() or
                query_lower in mem.value.lower() or
                any(query_lower in tag.lower() for tag in mem.tags)):
                mem.access_count += 1
                results.append(mem)
        
        self._save()
        return results
    
    def get_by_category(self, category: str) -> List[Memory]:
        """Get all memories in a category"""
        return [m for m in self.memories.values() if m.category == category]
    
    def forget(self, key: str) -> bool:
        """Remove a memory"""
        if key in self.memories:
            del self.memories[key]
            self._save()
            return True
        return False


# ============================================================================
# PERSISTENT MEMORY ENGINE
# ============================================================================

class PersistentMemoryEngine:
    """Main engine coordinating all memory subsystems"""
    
    def __init__(self, config: PersistentMemoryConfig = None):
        self.config = config or PersistentMemoryConfig()
        self.base_dir = Path(self.config.base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize encryption
        self.encryption = CredentialEncryption()
        
        # Initialize subsystems
        self.credentials = CredentialManager(self.base_dir, self.encryption)
        self.requirements = RequirementTracker(self.base_dir)
        self.clarifications = ClarificationCollector(self.base_dir)
        self.memories = MemoryStore(self.base_dir)
        
        logger.info(f"🧠 Persistent Memory Engine initialized at {self.base_dir}")
    
    def get_full_context(self) -> Dict[str, Any]:
        """Get complete context summary"""
        return {
            "credentials_count": len(self.credentials.credentials),
            "credentials_resources": [c.resource for c in self.credentials.credentials.values()],
            "active_requirements": [r.to_dict() for r in self.requirements.get_active_requirements()],
            "pending_clarifications": [c.to_dict() for c in self.clarifications.get_pending()],
            "memories_by_category": {
                cat: [m.to_dict() for m in self.memories.get_by_category(cat)]
                for cat in set(m.category for m in self.memories.memories.values())
            }
        }

    def search(self, query: str, category: str = "") -> List[Dict[str, Any]]:
        """Search across all memory subsystems.

        Args:
            query: Search string to match
            category: Optional category filter ('credentials', 'requirements',
                      'clarifications', 'memories', or '' for all)

        Returns:
            List of matching results with source labels
        """
        results = []
        query_lower = query.lower()

        # Search credentials
        if not category or category == "credentials":
            for cred in self.credentials.search_credentials(query):
                cred["_source"] = "credentials"
                results.append(cred)

        # Search requirements
        if not category or category == "requirements":
            for req in self.requirements.search_requirements(query):
                d = req.to_dict()
                d["_source"] = "requirements"
                results.append(d)

        # Search clarifications
        if not category or category == "clarifications":
            for clar in self.clarifications.get_all_clarifications():
                if (query_lower in clar.get("question", "").lower()
                        or query_lower in clar.get("context", "").lower()
                        or query_lower in str(clar.get("answer", "")).lower()):
                    clar["_source"] = "clarifications"
                    results.append(clar)

        # Search general memories
        if not category or category == "memories":
            for mem in self.memories.recall(query, category="" ):
                d = mem.to_dict()
                d["_source"] = "memories"
                results.append(d)

        return results


# ============================================================================
# GLOBAL INSTANCE
# ============================================================================

_memory_engine: Optional[PersistentMemoryEngine] = None


def get_memory_engine() -> PersistentMemoryEngine:
    """Get or create the global memory engine instance"""
    global _memory_engine
    if _memory_engine is None:
        _memory_engine = PersistentMemoryEngine()
    return _memory_engine


def init_memory_engine(config: PersistentMemoryConfig = None) -> PersistentMemoryEngine:
    """Initialize the global memory engine with config"""
    global _memory_engine
    _memory_engine = PersistentMemoryEngine(config)
    return _memory_engine

# Backward-compatible aliases
UserRequirement = Requirement
