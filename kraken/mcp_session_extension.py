"""
Kraken AI v7.0 - MCP Session Extension

This module extends the MCP client with session management tools.
Import and call extend_mcp_with_sessions() after setup_mcp_server().

Usage:
    mcp = setup_mcp_server(kraken_client)
    extend_mcp_with_sessions(mcp, kraken_client)
"""

import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class KrakenColors:
    """Color definitions for consistent styling."""
    MATRIX_GREEN = '\033[38;5;46m'
    NEON_BLUE = '\033[38;5;51m'
    ELECTRIC_PURPLE = '\033[38;5;129m'
    CYBER_ORANGE = '\033[38;5;208m'
    HACKER_RED = '\033[38;5;196m'
    CRIMSON = '\033[38;5;160m'
    SUCCESS = '\033[38;5;46m'
    WARNING = '\033[38;5;208m'
    ERROR = '\033[38;5;196m'
    RESET = '\033[0m'
    BOLD = '\033[1m'


def extend_mcp_with_sessions(mcp, kraken_client) -> None:
    """
    Extend the MCP server with session management tools.
    
    Args:
        mcp: FastMCP instance
        kraken_client: KrakenClient instance
    """
    
    # ============================================================================
    # SESSION MANAGEMENT TOOLS
    # ============================================================================
    
    @mcp.tool()
    def session_create(target: str = "", objective: str = "comprehensive", metadata: str = "{}") -> Dict[str, Any]:
        """
        Create a new pentest session. All tool executions and findings will be tracked.
        
        Args:
            target: Target domain, IP, or description
            objective: Session objective - "comprehensive", "quick", or "stealth"
            metadata: JSON string with additional metadata
            
        Returns:
            Session creation result with session_id
        """
        import json
        try:
            meta = json.loads(metadata) if metadata else {}
        except Exception:
            meta = {}
            
        data = {
            "target": target,
            "objective": objective,
            "metadata": meta
        }
        
        logger.info(f"{KrakenColors.NEON_BLUE}📋 Creating new pentest session for: {target}{KrakenColors.RESET}")
        result = kraken_client.safe_post("api/sessions/create", data)
        
        if result.get("success"):
            session_id = result.get("session_id", "unknown")
            logger.info(f"{KrakenColors.SUCCESS}✅ Session created: {session_id[:20]}...{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to create session{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def session_load(session_id: str) -> Dict[str, Any]:
        """
        Load/resume an existing pentest session.
        
        Args:
            session_id: Session ID to load (can be partial)
            
        Returns:
            Loaded session data
        """
        logger.info(f"{KrakenColors.NEON_BLUE}📂 Loading session: {session_id}{KrakenColors.RESET}")
        result = kraken_client.safe_post(f"api/sessions/load/{session_id}", {})
        
        if result.get("success"):
            session = result.get("session", {})
            target = session.get("target", "unknown")
            logger.info(f"{KrakenColors.SUCCESS}✅ Session loaded - Target: {target}{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to load session{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def session_list() -> Dict[str, Any]:
        """
        List all available pentest sessions.
        
        Returns:
            List of sessions with their details
        """
        logger.info(f"{KrakenColors.NEON_BLUE}📋 Listing all sessions{KrakenColors.RESET}")
        result = kraken_client.safe_get("api/sessions/list")
        
        if result.get("success"):
            count = result.get("count", 0)
            logger.info(f"{KrakenColors.SUCCESS}✅ Found {count} session(s){KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to list sessions{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def session_current() -> Dict[str, Any]:
        """
        Get the current active session details.
        
        Returns:
            Current session data or error if no session is active
        """
        logger.info(f"{KrakenColors.NEON_BLUE}📋 Getting current session{KrakenColors.RESET}")
        result = kraken_client.safe_get("api/sessions/current")
        
        if result.get("success"):
            session = result.get("session", {})
            target = session.get("target", "unknown")
            phase = session.get("current_phase", "unknown")
            logger.info(f"{KrakenColors.SUCCESS}✅ Current session - Target: {target}, Phase: {phase}{KrakenColors.RESET}")
        else:
            logger.warning(f"{KrakenColors.WARNING}⚠️ No active session{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def session_save() -> Dict[str, Any]:
        """
        Save the current session to disk.
        
        Returns:
            Save operation result
        """
        logger.info(f"{KrakenColors.NEON_BLUE}💾 Saving current session{KrakenColors.RESET}")
        result = kraken_client.safe_post("api/sessions/save", {})
        
        if result.get("success"):
            logger.info(f"{KrakenColors.SUCCESS}✅ Session saved{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to save session{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def session_update(current_phase: str = "", custom_data: str = "{}") -> Dict[str, Any]:
        """
        Update the current session with new data.
        
        Args:
            current_phase: New phase (e.g., "reconnaissance", "scanning", "exploitation")
            custom_data: JSON string with custom data to store
            
        Returns:
            Update operation result
        """
        import json
        
        data = {}
        if current_phase:
            data["current_phase"] = current_phase
        
        try:
            custom = json.loads(custom_data) if custom_data and custom_data != "{}" else {}
            if custom:
                data["custom_data"] = custom
        except Exception:
            pass
        
        logger.info(f"{KrakenColors.NEON_BLUE}🔄 Updating session{KrakenColors.RESET}")
        result = kraken_client.safe_post("api/sessions/update", data)
        
        if result.get("success"):
            logger.info(f"{KrakenColors.SUCCESS}✅ Session updated{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to update session{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def session_add_finding(
        finding_type: str,
        severity: str = "info",
        title: str = "",
        description: str = "",
        evidence: str = "",
        cve: str = "",
        extra_data: str = "{}"
    ) -> Dict[str, Any]:
        """
        Add a security finding to the current session.
        
        Args:
            finding_type: Type of finding (e.g., "vulnerability", "misconfiguration", "info")
            severity: Severity level - "critical", "high", "medium", "low", "info"
            title: Finding title
            description: Detailed description
            evidence: Evidence/proof of the finding
            cve: Associated CVE ID if applicable
            extra_data: JSON string with additional finding data
            
        Returns:
            Operation result with findings count
        """
        import json
        
        finding = {
            "type": finding_type,
            "severity": severity,
            "title": title or f"{finding_type} Finding",
            "description": description,
            "evidence": evidence
        }
        
        if cve:
            finding["cve"] = cve
            
        try:
            extra = json.loads(extra_data) if extra_data and extra_data != "{}" else {}
            finding.update(extra)
        except Exception:
            pass
        
        logger.info(f"{KrakenColors.CRIMSON}🎯 Adding finding: [{severity.upper()}] {finding.get('title')}{KrakenColors.RESET}")
        result = kraken_client.safe_post("api/sessions/finding", finding)
        
        if result.get("success"):
            count = result.get("findings_count", 0)
            logger.info(f"{KrakenColors.SUCCESS}✅ Finding added (total: {count}){KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to add finding{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def session_context_summary() -> Dict[str, Any]:
        """
        Get a summary of the current session context. Useful for AI to understand current state.
        
        Returns:
            Context summary with session info, findings count, tools executed, etc.
        """
        logger.info(f"{KrakenColors.NEON_BLUE}📊 Getting context summary{KrakenColors.RESET}")
        result = kraken_client.safe_get("api/sessions/context-summary")
        
        if result.get("success"):
            summary = result.get("summary", {})
            if summary.get("has_session"):
                target = summary.get("target", "unknown")
                findings = summary.get("findings_count", 0)
                tools = summary.get("tools_executed", 0)
                logger.info(f"{KrakenColors.SUCCESS}✅ Context: {target} | {findings} findings | {tools} tools run{KrakenColors.RESET}")
            else:
                logger.info(f"{KrakenColors.WARNING}⚠️ No active session{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to get context{KrakenColors.RESET}")
            
        return result
    
    
    # ============================================================================
    # CHECKPOINT TOOLS
    # ============================================================================
    
    @mcp.tool()
    def checkpoint_create(
        task_id: str,
        task_name: str,
        current_step: int = 0,
        total_steps: int = 100,
        state_data: str = "{}"
    ) -> Dict[str, Any]:
        """
        Create a checkpoint for a long-running task. Use this to save progress.
        
        Args:
            task_id: Unique identifier for the task
            task_name: Human-readable task name
            current_step: Current progress step
            total_steps: Total steps expected
            state_data: JSON string with task state to preserve
            
        Returns:
            Checkpoint creation result
        """
        import json
        
        try:
            state = json.loads(state_data) if state_data and state_data != "{}" else {}
        except Exception:
            state = {}
        
        data = {
            "task_id": task_id,
            "task_name": task_name,
            "current_step": current_step,
            "total_steps": total_steps,
            "state_data": state
        }
        
        progress = (current_step / total_steps * 100) if total_steps > 0 else 0
        logger.info(f"{KrakenColors.ELECTRIC_PURPLE}💾 Creating checkpoint: {task_name} ({progress:.1f}%){KrakenColors.RESET}")
        result = kraken_client.safe_post("api/sessions/checkpoint", data)
        
        if result.get("success"):
            cp_id = result.get("checkpoint_id", "unknown")
            logger.info(f"{KrakenColors.SUCCESS}✅ Checkpoint created: {cp_id[:20]}...{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to create checkpoint{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def checkpoint_get_latest(task_id: str) -> Dict[str, Any]:
        """
        Get the latest checkpoint for a task. Use this to resume a task.
        
        Args:
            task_id: Task ID to get checkpoint for
            
        Returns:
            Latest checkpoint data with saved state
        """
        logger.info(f"{KrakenColors.ELECTRIC_PURPLE}📂 Getting latest checkpoint for: {task_id}{KrakenColors.RESET}")
        result = kraken_client.safe_get(f"api/sessions/checkpoint/{task_id}/latest")
        
        if result.get("success"):
            checkpoint = result.get("checkpoint", {})
            progress = checkpoint.get("progress_percent", 0)
            logger.info(f"{KrakenColors.SUCCESS}✅ Checkpoint found at {progress:.1f}% progress{KrakenColors.RESET}")
        else:
            logger.warning(f"{KrakenColors.WARNING}⚠️ No checkpoint found for task{KrakenColors.RESET}")
            
        return result
    
    
    # ============================================================================
    # TASK LOGGING TOOLS
    # ============================================================================
    
    @mcp.tool()
    def task_start(task_name: str, target: str = "", tool: str = "", metadata: str = "{}") -> Dict[str, Any]:
        """
        Start logging for a new task. Call this before beginning a multi-step operation.
        
        Args:
            task_name: Name of the task
            target: Target being worked on
            tool: Tool being used
            metadata: JSON string with additional metadata
            
        Returns:
            Task start result with task_id
        """
        import json
        
        try:
            meta = json.loads(metadata) if metadata and metadata != "{}" else {}
        except Exception:
            meta = {}
        
        data = {
            "task_name": task_name,
            "target": target,
            "tool": tool,
            "metadata": meta
        }
        
        logger.info(f"{KrakenColors.CYBER_ORANGE}▶️ Starting task: {task_name}{KrakenColors.RESET}")
        result = kraken_client.safe_post("api/sessions/task/start", data)
        
        if result.get("success"):
            task_id = result.get("task_id", "unknown")
            logger.info(f"{KrakenColors.SUCCESS}✅ Task started: {task_id[:20]}...{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to start task{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def task_end(task_id: str = "", status: str = "completed", result_data: str = "{}", error: str = "") -> Dict[str, Any]:
        """
        End a task and record its result.
        
        Args:
            task_id: Task ID to end (uses current task if empty)
            status: Final status - "completed" or "failed"
            result_data: JSON string with task results
            error: Error message if task failed
            
        Returns:
            Task end result
        """
        import json
        
        try:
            result_obj = json.loads(result_data) if result_data and result_data != "{}" else {}
        except Exception:
            result_obj = {}
        
        data = {
            "task_id": task_id,
            "status": status,
            "result": result_obj,
            "error": error
        }
        
        logger.info(f"{KrakenColors.CYBER_ORANGE}⏹️ Ending task: {task_id or 'current'} ({status}){KrakenColors.RESET}")
        result = kraken_client.safe_post("api/sessions/task/end", data)
        
        if result.get("success"):
            logger.info(f"{KrakenColors.SUCCESS}✅ Task ended{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to end task{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def task_log(message: str, level: str = "info", task_id: str = "", data: str = "{}") -> Dict[str, Any]:
        """
        Log a message for the current task.
        
        Args:
            message: Log message
            level: Log level - "debug", "info", "warning", "error", "success", "critical"
            task_id: Task ID (uses current if empty)
            data: JSON string with additional data
            
        Returns:
            Log operation result
        """
        import json
        
        try:
            extra = json.loads(data) if data and data != "{}" else {}
        except Exception:
            extra = {}
        
        payload = {
            "message": message,
            "level": level,
            "task_id": task_id,
            "data": extra
        }
        
        return kraken_client.safe_post("api/sessions/task/log", payload)
    
    
    @mcp.tool()
    def logs_recent(count: int = 50) -> Dict[str, Any]:
        """
        Get recent log entries.
        
        Args:
            count: Number of entries to retrieve
            
        Returns:
            Recent log entries
        """
        logger.info(f"{KrakenColors.NEON_BLUE}📜 Getting recent logs ({count}){KrakenColors.RESET}")
        result = kraken_client.safe_get("api/sessions/logs/recent", {"count": count})
        
        if result.get("success"):
            entries = result.get("count", 0)
            logger.info(f"{KrakenColors.SUCCESS}✅ Retrieved {entries} log entries{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to get logs{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def session_stats() -> Dict[str, Any]:
        """
        Get session and task statistics.
        
        Returns:
            Statistics about sessions and tasks
        """
        logger.info(f"{KrakenColors.NEON_BLUE}📊 Getting statistics{KrakenColors.RESET}")
        result = kraken_client.safe_get("api/sessions/stats")
        
        if result.get("success"):
            stats = result.get("stats", {})
            sessions = stats.get("sessions", {})
            tasks = stats.get("tasks", {})
            logger.info(f"{KrakenColors.SUCCESS}✅ Sessions: {sessions.get('total', 0)} | Tasks: {tasks.get('total_tasks', 0)}{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to get statistics{KrakenColors.RESET}")
            
        return result
    
    
    logger.info(f"{KrakenColors.MATRIX_GREEN}✅ v7.0 Session Management Tools Added to MCP{KrakenColors.RESET}")
