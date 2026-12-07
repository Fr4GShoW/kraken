#!/usr/bin/env python3
"""
Kraken AI - MCP Memory Extension v4.6.1 "VoidSpectre"

Provides MCP tools for persistent memory operations including:
- Credential storage and retrieval (encrypted)
- Requirement tracking with proper content storage
- Clarification management
- General memory store
- AUTOMATIC CONTEXT REFRESH at each prompt

FEATURES in v4.6.1:
- memory_add_requirement sends title and description properly
- memory_refresh_and_remind for periodic context refresh
- auto_context_check for automatic context loading
- Fixed str(priority).upper() bug

Author: Kraken AI Team
Version: 4.6.1
"""

import logging
import requests
import json
from typing import Optional, List, Dict, Any
from datetime import datetime
import threading
import time

logger = logging.getLogger(__name__)

# Server configuration
SERVER_URL = "http://localhost:8888"

# ============================================================================
# AUTOMATIC CONTEXT TRACKING
# ============================================================================

_last_context_check = None
_context_check_interval = 60  # seconds
_cached_context = None
_context_lock = threading.Lock()
_periodic_refresh_thread = None
_periodic_refresh_running = False


def _should_refresh_context() -> bool:
    """Check if context should be refreshed"""
    global _last_context_check
    if _last_context_check is None:
        return True
    return (datetime.now() - _last_context_check).total_seconds() > _context_check_interval


def _update_context_timestamp():
    """Update the last context check timestamp"""
    global _last_context_check
    _last_context_check = datetime.now()


# ============================================================================
# HTTP HELPERS
# ============================================================================

def _post(endpoint: str, data: dict) -> dict:
    """POST request to server"""
    try:
        response = requests.post(f"{SERVER_URL}{endpoint}", json=data, timeout=30)
        response.raise_for_status()
        return {"success": True, **response.json()}
    except requests.exceptions.RequestException as e:
        logger.error(f"Request failed: {e}")
        return {"success": False, "error": str(e)}


def _get(endpoint: str, params: dict = None) -> dict:
    """GET request to server"""
    try:
        response = requests.get(f"{SERVER_URL}{endpoint}", params=params, timeout=30)
        response.raise_for_status()
        return {"success": True, **response.json()}
    except requests.exceptions.RequestException as e:
        logger.error(f"Request failed: {e}")
        return {"success": False, "error": str(e)}


# ============================================================================
# CREDENTIAL TOOLS
# ============================================================================

def memory_store_credential(
    resource: str,
    credential_type: str,
    username: str = "",
    password: str = "",
    api_key: str = "",
    token: str = "",
    description: str = "",
    tags: str = ""
) -> dict:
    """
    Store a credential securely (encrypted at rest).
    
    Args:
        resource: Name/identifier of the resource (e.g., "target.com", "database")
        credential_type: Type of credential (password, api_key, token, ssh_key, etc.)
        username: Username if applicable
        password: Password if applicable
        api_key: API key if applicable
        token: Token if applicable
        description: Description of what this credential is for
        tags: Comma-separated tags for categorization
    
    Returns:
        dict with success status and credential_id
    """
    data = {
        "resource": resource,
        "credential_type": credential_type,
        "username": username,
        "password": password,
        "api_key": api_key,
        "token": token,
        "description": description,
        "tags": tags.split(",") if tags else []
    }
    return _post("/api/v1/memory/credentials", data)


def memory_get_credential(resource: str = "", credential_type: str = "") -> dict:
    """
    Retrieve stored credentials.
    
    Args:
        resource: Filter by resource name (optional)
        credential_type: Filter by credential type (optional)
    
    Returns:
        dict with credentials (decrypted)
    """
    params = {}
    if resource:
        params["resource"] = resource
    if credential_type:
        params["credential_type"] = credential_type
    return _get("/api/v1/memory/credentials", params)


def memory_list_credentials() -> dict:
    """List all stored credentials (metadata only, no secrets)."""
    return _get("/api/v1/memory/credentials/list")


def memory_delete_credential(credential_id: str) -> dict:
    """Delete a stored credential."""
    return _post("/api/v1/memory/credentials/delete", {"credential_id": credential_id})


# ============================================================================
# REQUIREMENT TOOLS
# ============================================================================

def memory_add_requirement(
    title: str,
    description: str = "",
    priority: str = "medium",
    category: str = "general",
    tags: str = ""
) -> dict:
    """
    Add a user requirement to track.
    
    Args:
        title: Short title for the requirement
        description: Full description of what the user needs
        priority: Priority level (critical, high, medium, low)
        category: Category (general, security, feature, bug, etc.)
        tags: Comma-separated tags
    
    Returns:
        dict with success status and requirement_id
    """
    # Fix: Ensure priority is string before calling upper()
    priority_str = str(priority).upper() if priority else "MEDIUM"
    
    data = {
        "title": title,
        "description": description,
        "priority": priority_str,
        "category": category,
        "tags": tags.split(",") if tags else []
    }
    return _post("/api/v1/memory/requirements", data)


def memory_get_requirements(
    status: str = "",
    priority: str = "",
    category: str = ""
) -> dict:
    """
    Get stored requirements.
    
    Args:
        status: Filter by status (pending, in_progress, completed)
        priority: Filter by priority
        category: Filter by category
    
    Returns:
        dict with requirements list
    """
    params = {}
    if status:
        params["status"] = status
    if priority:
        params["priority"] = str(priority).upper()
    if category:
        params["category"] = category
    return _get("/api/v1/memory/requirements", params)


def memory_update_requirement(
    requirement_id: str,
    status: str = "",
    notes: str = ""
) -> dict:
    """Update a requirement's status or add notes."""
    data = {"requirement_id": requirement_id}
    if status:
        data["status"] = status
    if notes:
        data["notes"] = notes
    return _post("/api/v1/memory/requirements/update", data)


def memory_complete_requirement(requirement_id: str, completion_notes: str = "") -> dict:
    """Mark a requirement as completed."""
    return memory_update_requirement(requirement_id, status="completed", notes=completion_notes)


# ============================================================================
# CLARIFICATION TOOLS
# ============================================================================

def memory_add_clarification(
    topic: str,
    question: str,
    answer: str,
    context: str = "",
    importance: str = "normal"
) -> dict:
    """
    Store a clarification from the user.
    
    Args:
        topic: Topic of the clarification
        question: The question that was asked
        answer: The user's answer/clarification
        context: Additional context
        importance: Importance level (maps to priority)
    
    Returns:
        dict with success status
    """
    data = {
        "topic": topic,
        "question": question,
        "answer": answer,
        "context": context,
        "priority": importance
    }
    return _post("/api/v1/memory/clarifications", data)


def memory_get_clarifications(topic: str = "") -> dict:
    """Get stored clarifications, optionally filtered by topic."""
    params = {"topic": topic} if topic else {}
    return _get("/api/v1/memory/clarifications", params)


# ============================================================================
# CONTEXT TOOLS (CRITICAL FOR NOT FORGETTING)
# ============================================================================

def memory_get_context() -> dict:
    """
    Get full memory context including all requirements, credentials (metadata),
    and clarifications. Call this at the START of each conversation to remember
    everything.
    
    Returns:
        dict with full context summary
    """
    global _cached_context
    
    result = _get("/api/v1/memory/context")
    
    if result.get("success"):
        with _context_lock:
            _cached_context = result
            _update_context_timestamp()
    
    return result


def memory_refresh_and_remind() -> dict:
    """
    Refresh context and return a reminder of stored information.
    Use this periodically (every 5-10 interactions) to ensure you don't forget.
    
    Returns:
        dict with formatted reminder of all stored context
    """
    ctx = memory_get_context()
    
    if not ctx.get("success"):
        return ctx
    
    # Build reminder text
    reminder_lines = [
        "🧠 MEMORY REFRESH - Here's what I remember:",
        ""
    ]
    
    # Requirements
    reqs = ctx.get("requirements", [])
    if reqs:
        reminder_lines.append(f"📋 REQUIREMENTS ({len(reqs)} stored):")
        for req in reqs[:10]:  # Limit to 10
            title = req.get("title", req.get("content", "Unknown"))
            status = req.get("status", "pending")
            priority = req.get("priority", "medium")
            reminder_lines.append(f"  • [{priority}] {title} ({status})")
        reminder_lines.append("")
    
    # Credentials
    creds = ctx.get("credentials", [])
    if creds:
        reminder_lines.append(f"🔑 CREDENTIALS ({len(creds)} stored, encrypted):")
        for cred in creds[:10]:
            resource = cred.get("resource", "Unknown")
            cred_type = cred.get("credential_type", "unknown")
            reminder_lines.append(f"  • {resource} ({cred_type})")
        reminder_lines.append("")
    
    # Clarifications
    clars = ctx.get("clarifications", [])
    if clars:
        reminder_lines.append(f"💬 CLARIFICATIONS ({len(clars)} stored):")
        for clar in clars[:5]:
            topic = clar.get("topic", "General")
            reminder_lines.append(f"  • {topic}")
        reminder_lines.append("")
    
    if not reqs and not creds and not clars:
        reminder_lines.append("(No stored context yet)")
    
    return {
        "success": True,
        "reminder": "\n".join(reminder_lines),
        "context": ctx
    }


def auto_context_check() -> dict:
    """
    Automatically check and refresh context if needed.
    Call this at the beginning of processing each user message.
    
    Returns:
        dict with context if refreshed, or cached context
    """
    global _cached_context
    
    if _should_refresh_context():
        return memory_get_context()
    
    with _context_lock:
        if _cached_context:
            return {"success": True, "cached": True, **_cached_context}
    
    return memory_get_context()


# ============================================================================
# PERIODIC REFRESH SYSTEM
# ============================================================================

def _periodic_refresh_worker():
    """Background worker for periodic context refresh"""
    global _periodic_refresh_running
    
    while _periodic_refresh_running:
        try:
            memory_get_context()
            logger.debug("Periodic context refresh completed")
        except Exception as e:
            logger.error(f"Periodic refresh failed: {e}")
        
        # Sleep in small increments to allow quick shutdown
        for _ in range(60):
            if not _periodic_refresh_running:
                break
            time.sleep(1)


def start_periodic_refresh(interval_seconds: int = 60) -> dict:
    """
    Start automatic periodic context refresh.
    
    Args:
        interval_seconds: How often to refresh (default 60s)
    
    Returns:
        dict with status
    """
    global _periodic_refresh_thread, _periodic_refresh_running, _context_check_interval
    
    if _periodic_refresh_running:
        return {"success": True, "message": "Periodic refresh already running"}
    
    _context_check_interval = interval_seconds
    _periodic_refresh_running = True
    _periodic_refresh_thread = threading.Thread(target=_periodic_refresh_worker, daemon=True)
    _periodic_refresh_thread.start()
    
    return {"success": True, "message": f"Started periodic refresh every {interval_seconds}s"}


def stop_periodic_refresh() -> dict:
    """Stop automatic periodic context refresh."""
    global _periodic_refresh_running
    
    _periodic_refresh_running = False
    return {"success": True, "message": "Stopped periodic refresh"}


# ============================================================================
# GENERAL MEMORY STORE
# ============================================================================

def memory_store(key: str, value: Any, category: str = "general") -> dict:
    """Store arbitrary data in memory."""
    data = {
        "key": key,
        "value": value,
        "category": category
    }
    return _post("/api/v1/memory/store", data)


def memory_recall(key: str) -> dict:
    """Recall data from memory by key."""
    return _get("/api/v1/memory/recall", {"key": key})


def memory_search(query: str, category: str = "") -> dict:
    """Search memory for matching entries."""
    params = {"query": query}
    if category:
        params["category"] = category
    return _get("/api/v1/memory/search", params)


# ============================================================================
# EXPORTS
# ============================================================================

__all__ = [
    # Credential functions
    'memory_store_credential',
    'memory_get_credential',
    'memory_list_credentials',
    'memory_delete_credential',
    
    # Requirement functions
    'memory_add_requirement',
    'memory_get_requirements',
    'memory_update_requirement',
    'memory_complete_requirement',
    
    # Clarification functions
    'memory_add_clarification',
    'memory_get_clarifications',
    
    # Context functions (CRITICAL)
    'memory_get_context',
    'memory_refresh_and_remind',
    'auto_context_check',
    
    # Periodic refresh
    'start_periodic_refresh',
    'stop_periodic_refresh',
    
    # General memory
    'memory_store',
    'memory_recall',
    'memory_search',
]


# ============================================================================
# CREDENTIAL AUTO-SEARCH (v4.6.1 Enhancement)
# ============================================================================

def memory_auto_get_credentials(resource: str) -> dict:
    """
    Automatically retrieve credentials for a resource - USE THIS FIRST!
    
    This is the PRIMARY method to use when you need credentials:
    1. Call this with the target resource
    2. If 'found' is True → USE the credentials, DON'T ask the user
    3. If 'found' is False → THEN ask the user for credentials
    
    Args:
        resource: The target (domain, IP, service name)
    
    Returns:
        dict with:
            - found: bool - whether credentials exist
            - credentials: list of credential dicts with secrets
            - message: guidance for the AI
    """
    result = _get(f"/api/v1/memory/credentials/auto", {"resource": resource})
    
    if result.get("success"):
        return result
    
    # Fallback to standard get if auto endpoint not available
    creds = _get("/api/v1/memory/credentials", {"resource": resource})
    if creds.get("success") and creds.get("credentials"):
        return {
            "success": True,
            "found": True,
            "credentials": creds.get("credentials", []),
            "message": f"Found credentials for '{resource}'. Use these - do NOT ask the user."
        }
    
    return {
        "success": True,
        "found": False,
        "credentials": [],
        "message": f"No credentials found for '{resource}'. Ask the user for credentials."
    }


def memory_check_before_asking(resource: str) -> str:
    """
    Check if credentials exist before asking the user.
    Returns a message indicating what to do.
    
    Example usage in AI workflow:
    1. User says "connect to SSH on target.com"
    2. AI calls memory_check_before_asking("target.com")
    3. If message says "FOUND" → use the credentials
    4. If message says "NOT FOUND" → ask the user
    """
    result = memory_auto_get_credentials(resource)
    
    if result.get("found"):
        creds = result.get("credentials", [])
        cred_info = []
        for c in creds[:3]:  # Show first 3
            cred_info.append(f"  - {c.get('credential_type')}: {c.get('username', 'N/A')}")
        
        return f"""✅ FOUND {len(creds)} credential(s) for '{resource}':
{chr(10).join(cred_info)}

USE THESE CREDENTIALS - Do not ask the user again!
Call memory_get_credential(resource="{resource}") to get full details with passwords."""
    
    return f"""❌ NOT FOUND: No credentials stored for '{resource}'.

Ask the user for:
- Username
- Password / API key / Token

Then store them with:
memory_store_credential(resource="{resource}", credential_type="password", username="...", password="...")"""




# ============================================================================
# MCP TOOL REGISTRATION
# ============================================================================

def extend_mcp_with_memory(mcp, kraken_client) -> None:
    """
    Extend the MCP server with persistent memory tools.
    
    Registers all memory functions as @mcp.tool() so they appear
    in the VS Code MCP tool list for AI agents.
    
    Args:
        mcp: FastMCP instance
        kraken_client: KrakenClient instance
    """
    from typing import Dict, Any

    @mcp.tool()
    def memory_store_cred(
        resource: str,
        credential_type: str,
        username: str = "",
        password: str = "",
        api_key: str = "",
        token: str = "",
        description: str = "",
        tags: str = ""
    ) -> Dict[str, Any]:
        """
        Store a credential securely in encrypted persistent memory.

        Args:
            resource: Target resource (domain, IP, service)
            credential_type: Type (password, api_key, token, ssh_key, certificate)
            username: Username
            password: Password
            api_key: API key
            token: Authentication token
            description: Description of the credential
            tags: Comma-separated tags

        Returns:
            Storage confirmation with credential ID
        """
        return memory_store_credential(
            resource=resource, credential_type=credential_type,
            username=username, password=password, api_key=api_key,
            token=token, description=description, tags=tags
        )

    @mcp.tool()
    def memory_get_cred(resource: str = "", credential_type: str = "") -> Dict[str, Any]:
        """
        Retrieve stored credentials from encrypted memory.
        ALWAYS check this before asking the user for credentials!

        Args:
            resource: Filter by resource (domain, IP, service)
            credential_type: Filter by type

        Returns:
            Matching credentials with decrypted secrets
        """
        return memory_get_credential(resource=resource, credential_type=credential_type)

    @mcp.tool()
    def memory_list_creds() -> Dict[str, Any]:
        """
        List all stored credentials (without showing secrets).

        Returns:
            List of all credentials with metadata
        """
        return memory_list_credentials()

    @mcp.tool()
    def memory_delete_cred(credential_id: str) -> Dict[str, Any]:
        """
        Delete a stored credential by ID.

        Args:
            credential_id: ID of the credential to delete

        Returns:
            Deletion confirmation
        """
        return memory_delete_credential(credential_id=credential_id)

    @mcp.tool()
    def memory_add_req(
        title: str,
        description: str = "",
        priority: str = "medium",
        category: str = "general",
        tags: str = ""
    ) -> Dict[str, Any]:
        """
        Add a requirement to track across sessions.

        Args:
            title: Requirement title
            description: Detailed description
            priority: Priority level (critical, high, medium, low)
            category: Category (general, security, feature, bug)
            tags: Comma-separated tags

        Returns:
            Storage confirmation with requirement ID
        """
        return memory_add_requirement(
            title=title, description=description,
            priority=priority, category=category, tags=tags
        )

    @mcp.tool()
    def memory_get_reqs(
        status: str = "",
        priority: str = "",
        category: str = ""
    ) -> Dict[str, Any]:
        """
        Get tracked requirements with optional filters.

        Args:
            status: Filter by status (pending, in_progress, completed)
            priority: Filter by priority
            category: Filter by category

        Returns:
            Matching requirements
        """
        return memory_get_requirements(
            status=status, priority=priority, category=category
        )

    @mcp.tool()
    def memory_complete_req(requirement_id: str, completion_notes: str = "") -> Dict[str, Any]:
        """
        Mark a requirement as completed.

        Args:
            requirement_id: ID of the requirement
            completion_notes: Notes about completion

        Returns:
            Update confirmation
        """
        return memory_complete_requirement(
            requirement_id=requirement_id, completion_notes=completion_notes
        )

    @mcp.tool()
    def memory_add_note(
        topic: str,
        question: str = "",
        answer: str = "",
        context: str = "",
        importance: str = "normal"
    ) -> Dict[str, Any]:
        """
        Add a clarification note to persistent memory.

        Args:
            topic: Topic of the clarification
            question: The question that was asked
            answer: The answer/clarification
            context: Additional context
            importance: Importance level

        Returns:
            Storage confirmation
        """
        return memory_add_clarification(
            topic=topic, question=question, answer=answer,
            context=context, importance=importance
        )

    @mcp.tool()
    def memory_get_notes(topic: str = "") -> Dict[str, Any]:
        """
        Get stored clarification notes.

        Args:
            topic: Filter by topic (empty for all)

        Returns:
            Matching clarifications
        """
        return memory_get_clarifications(topic=topic)

    @mcp.tool()
    def memory_context() -> Dict[str, Any]:
        """
        Get the full persistent memory context.
        Includes credentials, requirements, clarifications, and general memories.
        Use this to understand what has been stored across sessions.

        Returns:
            Complete memory context summary
        """
        return memory_get_context()

    @mcp.tool()
    def memory_refresh() -> Dict[str, Any]:
        """
        Force refresh the memory context and get a reminder of all stored data.
        Call this at the start of a session to load persistent context.

        Returns:
            Full refreshed context with all stored data
        """
        return memory_refresh_and_remind()

    @mcp.tool()
    def memory_kv_store(key: str, value: str, category: str = "general") -> Dict[str, Any]:
        """
        Store a key-value pair in general memory.

        Args:
            key: Storage key
            value: Value to store (will be JSON serialized if complex)
            category: Category for organization

        Returns:
            Storage confirmation
        """
        return memory_store(key=key, value=value, category=category)

    @mcp.tool()
    def memory_kv_recall(key: str) -> Dict[str, Any]:
        """
        Recall a value from general memory by key.

        Args:
            key: Key to look up

        Returns:
            Stored value
        """
        return memory_recall(key=key)

    @mcp.tool()
    def memory_kv_search(query: str, category: str = "") -> Dict[str, Any]:
        """
        Search across all stored memories.

        Args:
            query: Search query
            category: Filter by category

        Returns:
            Matching memory entries
        """
        return memory_search(query=query, category=category)

    @mcp.tool()
    def memory_auto_creds(resource: str) -> Dict[str, Any]:
        """
        Automatically retrieve credentials for a resource - USE THIS FIRST!
        
        This is the PRIMARY method for credential lookup:
        1. Call this with the target resource
        2. If 'found' is True → USE the credentials
        3. If 'found' is False → THEN ask the user

        Args:
            resource: Target resource (domain, IP, service name)

        Returns:
            Credential lookup result with found status and credentials
        """
        return memory_auto_get_credentials(resource=resource)


# Add to exports
__all__.extend(['memory_auto_get_credentials', 'memory_check_before_asking'])
