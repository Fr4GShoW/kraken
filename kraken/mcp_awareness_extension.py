"""
Kraken AI v4.6.1 - MCP Awareness Extension

This module extends the MCP client with command awareness tools.
Import and call extend_mcp_with_awareness() after setup_mcp_server().

Usage:
    mcp = setup_mcp_server(kraken_client)
    extend_mcp_with_awareness(mcp, kraken_client)
"""

import logging
import json
from typing import Dict, Any, Optional, List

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


def extend_mcp_with_awareness(mcp, kraken_client) -> None:
    """
    Extend the MCP server with command awareness tools.
    
    Args:
        mcp: FastMCP instance
        kraken_client: KrakenClient instance
    """
    
    # ============================================================================
    # AWARENESS QUERY TOOLS
    # ============================================================================
    
    @mcp.tool()
    def awareness_get_state() -> Dict[str, Any]:
        """
        Get complete awareness state including all tracked commands, background tasks, and insights.
        Use this to understand what commands have been run and their results.
        
        Returns:
            Full awareness state with:
            - recent_commands: List of recent commands with status and insights
            - background_tasks: List of running background tasks
            - pending_backtracks: Actions that need to be retried
            - statistics: Overall execution statistics
            - tool_chain: Recent tool execution sequence
        """
        logger.info(f"{KrakenColors.NEON_BLUE}🧠 Getting awareness state{KrakenColors.RESET}")
        result = kraken_client.safe_get("api/awareness/state")
        
        if result.get("success"):
            state = result.get("awareness", {})
            stats = state.get("statistics", {})
            bg_tasks = state.get("background_tasks", [])
            backtracks = state.get("pending_backtracks", [])
            
            logger.info(f"{KrakenColors.SUCCESS}✅ Commands: {stats.get('total_commands', 0)} | "
                       f"Background: {len(bg_tasks)} | Backtracks: {len(backtracks)}{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to get awareness state{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def awareness_get_recent_commands(count: int = 20) -> Dict[str, Any]:
        """
        Get recent commands executed in this session.
        
        Args:
            count: Number of recent commands to retrieve (default: 20)
            
        Returns:
            List of recent commands with their status, results, and insights
        """
        logger.info(f"{KrakenColors.NEON_BLUE}📜 Getting {count} recent commands{KrakenColors.RESET}")
        result = kraken_client.safe_get("api/awareness/commands/recent", {"count": count})
        
        if result.get("success"):
            commands = result.get("commands", [])
            logger.info(f"{KrakenColors.SUCCESS}✅ Retrieved {len(commands)} commands{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to get recent commands{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def awareness_get_command(command_id: str) -> Dict[str, Any]:
        """
        Get detailed information about a specific command.
        
        Args:
            command_id: The command ID to look up
            
        Returns:
            Detailed command record including output, insights, and correlation data
        """
        logger.info(f"{KrakenColors.NEON_BLUE}🔍 Getting command: {command_id}{KrakenColors.RESET}")
        result = kraken_client.safe_get(f"api/awareness/command/{command_id}")
        
        if result.get("success"):
            command = result.get("command", {})
            logger.info(f"{KrakenColors.SUCCESS}✅ Found command: [{command.get('tool')}] {command.get('status')}{KrakenColors.RESET}")
        else:
            logger.warning(f"{KrakenColors.WARNING}⚠️ Command not found: {command_id}{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def awareness_search_commands(query: str, limit: int = 50) -> Dict[str, Any]:
        """
        Search through command history by tool name, target, or output content.
        
        Args:
            query: Search query (matches tool, target, command, or output)
            limit: Maximum number of results (default: 50)
            
        Returns:
            Matching commands with their details
        """
        logger.info(f"{KrakenColors.NEON_BLUE}🔎 Searching commands: '{query}'{KrakenColors.RESET}")
        result = kraken_client.safe_post("api/awareness/commands/search", {
            "query": query,
            "limit": limit
        })
        
        if result.get("success"):
            matches = result.get("commands", [])
            logger.info(f"{KrakenColors.SUCCESS}✅ Found {len(matches)} matching commands{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Search failed{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def awareness_get_commands_by_tool(tool: str) -> Dict[str, Any]:
        """
        Get all commands executed for a specific tool.
        
        Args:
            tool: Tool name (e.g., "nmap", "sqlmap", "nuclei")
            
        Returns:
            All commands for the specified tool with results and insights
        """
        logger.info(f"{KrakenColors.NEON_BLUE}🔧 Getting commands for tool: {tool}{KrakenColors.RESET}")
        result = kraken_client.safe_get(f"api/awareness/commands/by-tool/{tool}")
        
        if result.get("success"):
            commands = result.get("commands", [])
            logger.info(f"{KrakenColors.SUCCESS}✅ Found {len(commands)} commands for {tool}{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to get commands for tool{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def awareness_get_commands_by_target(target: str) -> Dict[str, Any]:
        """
        Get all commands executed against a specific target.
        
        Args:
            target: Target domain, IP, or URL
            
        Returns:
            All commands targeting the specified target with results
        """
        logger.info(f"{KrakenColors.NEON_BLUE}🎯 Getting commands for target: {target}{KrakenColors.RESET}")
        result = kraken_client.safe_get(f"api/awareness/commands/by-target/{target}")
        
        if result.get("success"):
            commands = result.get("commands", [])
            logger.info(f"{KrakenColors.SUCCESS}✅ Found {len(commands)} commands for {target}{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to get commands for target{KrakenColors.RESET}")
            
        return result
    
    
    # ============================================================================
    # BACKGROUND TASK TOOLS
    # ============================================================================
    
    @mcp.tool()
    def awareness_get_background_tasks() -> Dict[str, Any]:
        """
        Get all currently running background tasks.
        Background tasks are long-running commands (like sqlmap, large nmap scans)
        that continue executing while you perform other operations.
        
        Returns:
            List of background tasks with:
            - task_id: Unique task identifier
            - tool: Tool being executed
            - target: Target of the task
            - status: Current status
            - progress: Progress percentage (if available)
            - check_count: Number of status checks performed
        """
        logger.info(f"{KrakenColors.NEON_BLUE}🔄 Getting background tasks{KrakenColors.RESET}")
        result = kraken_client.safe_get("api/awareness/background-tasks")
        
        if result.get("success"):
            tasks = result.get("tasks", [])
            if tasks:
                logger.info(f"{KrakenColors.SUCCESS}✅ {len(tasks)} background task(s) running:{KrakenColors.RESET}")
                for t in tasks[:5]:
                    logger.info(f"   🔹 [{t.get('tool')}] {t.get('target')} - {t.get('status')}")
            else:
                logger.info(f"{KrakenColors.SUCCESS}✅ No background tasks running{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to get background tasks{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def awareness_wait_for_task(task_id: str, timeout: int = 300) -> Dict[str, Any]:
        """
        Wait for a specific background task to complete and get its results.
        
        Args:
            task_id: The background task ID to wait for
            timeout: Maximum seconds to wait (default: 300 = 5 minutes)
            
        Returns:
            Completed task with full results and insights
        """
        logger.info(f"{KrakenColors.ELECTRIC_PURPLE}⏳ Waiting for task: {task_id} (timeout: {timeout}s){KrakenColors.RESET}")
        result = kraken_client.safe_post("api/awareness/background-tasks/wait", {
            "task_id": task_id,
            "timeout": timeout
        })
        
        if result.get("success"):
            task = result.get("task", {})
            status = task.get("status", "unknown")
            if status == "completed":
                logger.info(f"{KrakenColors.SUCCESS}✅ Task completed: {task_id}{KrakenColors.RESET}")
            else:
                logger.warning(f"{KrakenColors.WARNING}⚠️ Task status: {status}{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Wait failed or timed out{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def awareness_check_task_status(task_id: str) -> Dict[str, Any]:
        """
        Check the status of a specific background task without waiting.
        
        Args:
            task_id: The background task ID to check
            
        Returns:
            Current task status and any available partial results
        """
        logger.info(f"{KrakenColors.NEON_BLUE}👁️ Checking task status: {task_id}{KrakenColors.RESET}")
        result = kraken_client.safe_get(f"api/awareness/background-tasks/{task_id}")
        
        if result.get("success"):
            task = result.get("task", {})
            status = task.get("status", "unknown")
            progress = task.get("progress_percent", 0)
            logger.info(f"{KrakenColors.SUCCESS}✅ Task {task_id}: {status} ({progress:.0f}% complete){KrakenColors.RESET}")
        else:
            logger.warning(f"{KrakenColors.WARNING}⚠️ Task not found: {task_id}{KrakenColors.RESET}")
            
        return result
    
    
    # ============================================================================
    # BACKTRACK AND RETRY TOOLS
    # ============================================================================
    
    @mcp.tool()
    def awareness_get_pending_backtracks() -> Dict[str, Any]:
        """
        Get commands that failed and need to be retried with different parameters.
        The system automatically detects failures and suggests modified commands.
        
        Returns:
            List of backtrack actions with:
            - action_id: Unique backtrack action ID
            - original_command_id: The failed command
            - reason: Why backtracking is needed (timeout, rate_limit, etc.)
            - new_command: Suggested retry command with adjusted parameters
            - priority: Priority level for the retry
        """
        logger.info(f"{KrakenColors.NEON_BLUE}↩️ Getting pending backtracks{KrakenColors.RESET}")
        result = kraken_client.safe_get("api/awareness/backtracks/pending")
        
        if result.get("success"):
            backtracks = result.get("backtracks", [])
            if backtracks:
                logger.info(f"{KrakenColors.WARNING}⚠️ {len(backtracks)} command(s) need retry:{KrakenColors.RESET}")
                for bt in backtracks[:5]:
                    logger.info(f"   🔄 {bt.get('reason')}: {bt.get('new_command', '')}")
            else:
                logger.info(f"{KrakenColors.SUCCESS}✅ No pending backtracks{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to get backtracks{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def awareness_execute_backtrack(action_id: str) -> Dict[str, Any]:
        """
        Execute a pending backtrack action (retry a failed command with new parameters).
        
        Args:
            action_id: The backtrack action ID to execute
            
        Returns:
            Result of the retried command
        """
        logger.info(f"{KrakenColors.CYBER_ORANGE}🔄 Executing backtrack: {action_id}{KrakenColors.RESET}")
        result = kraken_client.safe_post(f"api/awareness/backtracks/execute/{action_id}", {})
        
        if result.get("success"):
            new_cmd = result.get("new_command_id", "unknown")
            logger.info(f"{KrakenColors.SUCCESS}✅ Backtrack executed, new command: {new_cmd}{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Backtrack failed{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def awareness_get_failed_commands(limit: int = 10) -> Dict[str, Any]:
        """
        Get list of failed commands that may need attention.
        
        Args:
            limit: Maximum number of failed commands to retrieve
            
        Returns:
            Failed commands with error details and suggested fixes
        """
        logger.info(f"{KrakenColors.NEON_BLUE}❌ Getting failed commands{KrakenColors.RESET}")
        result = kraken_client.safe_get("api/awareness/commands/failed", {"limit": limit})
        
        if result.get("success"):
            failed = result.get("commands", [])
            logger.info(f"{KrakenColors.WARNING}⚠️ Found {len(failed)} failed command(s){KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to get failed commands{KrakenColors.RESET}")
            
        return result
    
    
    # ============================================================================
    # INSIGHT AND ANALYSIS TOOLS
    # ============================================================================
    
    @mcp.tool()
    def awareness_get_insights(command_id: str = "") -> Dict[str, Any]:
        """
        Get AI-generated insights from command results.
        Insights include discovered vulnerabilities, open ports, credentials, etc.
        
        Args:
            command_id: Specific command ID (empty = get insights from recent commands)
            
        Returns:
            List of insights extracted from command output
        """
        if command_id:
            logger.info(f"{KrakenColors.NEON_BLUE}💡 Getting insights for: {command_id}{KrakenColors.RESET}")
            result = kraken_client.safe_get(f"api/awareness/insights/{command_id}")
        else:
            logger.info(f"{KrakenColors.NEON_BLUE}💡 Getting recent insights{KrakenColors.RESET}")
            result = kraken_client.safe_get("api/awareness/insights")
        
        if result.get("success"):
            insights = result.get("insights", [])
            logger.info(f"{KrakenColors.SUCCESS}✅ Found {len(insights)} insights:{KrakenColors.RESET}")
            for i in insights[:5]:
                logger.info(f"   💡 {i}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to get insights{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def awareness_get_follow_up_suggestions(command_id: str) -> Dict[str, Any]:
        """
        Get suggested follow-up actions based on a command's results.
        For example, after nmap finds port 80, suggests running gobuster.
        
        Args:
            command_id: The command ID to get suggestions for
            
        Returns:
            List of suggested follow-up tools with reasons and priority
        """
        logger.info(f"{KrakenColors.NEON_BLUE}💭 Getting follow-up suggestions for: {command_id}{KrakenColors.RESET}")
        result = kraken_client.safe_get(f"api/awareness/suggestions/{command_id}")
        
        if result.get("success"):
            suggestions = result.get("suggestions", [])
            if suggestions:
                logger.info(f"{KrakenColors.SUCCESS}✅ Suggested follow-up actions:{KrakenColors.RESET}")
                for s in suggestions[:5]:
                    logger.info(f"   → {s.get('tool')}: {s.get('reason')}")
            else:
                logger.info(f"{KrakenColors.SUCCESS}✅ No follow-up suggestions{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to get suggestions{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def awareness_get_correlation(command_id: str) -> Dict[str, Any]:
        """
        Get commands that are correlated/related to a specific command.
        Correlation is based on target, temporal proximity, or tool chain.
        
        Args:
            command_id: The command ID to find correlations for
            
        Returns:
            Related commands and correlation clusters
        """
        logger.info(f"{KrakenColors.NEON_BLUE}🔗 Getting correlations for: {command_id}{KrakenColors.RESET}")
        result = kraken_client.safe_get(f"api/awareness/correlation/{command_id}")
        
        if result.get("success"):
            related = result.get("related_commands", [])
            logger.info(f"{KrakenColors.SUCCESS}✅ Found {len(related)} correlated commands{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to get correlations{KrakenColors.RESET}")
            
        return result
    
    
    # ============================================================================
    # CONTEXT AND STATISTICS
    # ============================================================================
    
    @mcp.tool()
    def awareness_set_context(target: str = "", session_id: str = "") -> Dict[str, Any]:
        """
        Set the current awareness context (target and session).
        All subsequent commands will be associated with this context.
        
        Args:
            target: Current target being tested
            session_id: Current session ID
            
        Returns:
            Updated context confirmation
        """
        data = {}
        if target:
            data["target"] = target
        if session_id:
            data["session_id"] = session_id
            
        logger.info(f"{KrakenColors.NEON_BLUE}🎯 Setting awareness context{KrakenColors.RESET}")
        result = kraken_client.safe_post("api/awareness/context", data)
        
        if result.get("success"):
            logger.info(f"{KrakenColors.SUCCESS}✅ Context set: target={target}, session={session_id}{KrakenColors.RESET}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to set context{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def awareness_get_statistics() -> Dict[str, Any]:
        """
        Get overall awareness statistics for the current session.
        
        Returns:
            Statistics including:
            - total_commands: Total commands executed
            - successful_commands: Commands that succeeded
            - failed_commands: Commands that failed
            - background_tasks: Number of background tasks
            - insights_generated: Total insights extracted
            - backtracks_triggered: Number of auto-retry triggers
        """
        logger.info(f"{KrakenColors.NEON_BLUE}📊 Getting awareness statistics{KrakenColors.RESET}")
        result = kraken_client.safe_get("api/awareness/statistics")
        
        if result.get("success"):
            stats = result.get("statistics", {})
            logger.info(f"{KrakenColors.SUCCESS}✅ Statistics:{KrakenColors.RESET}")
            logger.info(f"   Total: {stats.get('total_commands', 0)} | "
                       f"Success: {stats.get('successful_commands', 0)} | "
                       f"Failed: {stats.get('failed_commands', 0)}")
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to get statistics{KrakenColors.RESET}")
            
        return result
    
    
    @mcp.tool()
    def awareness_generate_report() -> Dict[str, Any]:
        """
        Generate a comprehensive awareness report for the current session.
        
        Returns:
            Formatted report with all commands, insights, and statistics
        """
        logger.info(f"{KrakenColors.NEON_BLUE}📋 Generating awareness report{KrakenColors.RESET}")
        result = kraken_client.safe_get("api/awareness/report")
        
        if result.get("success"):
            logger.info(f"{KrakenColors.SUCCESS}✅ Report generated{KrakenColors.RESET}")
            # Print the report if available
            report = result.get("report", "")
            if report:
                for line in report.split('\n')[:20]:
                    logger.info(line)
        else:
            logger.error(f"{KrakenColors.ERROR}❌ Failed to generate report{KrakenColors.RESET}")
            
        return result
    
    
    logger.info(f"{KrakenColors.MATRIX_GREEN}✅ v4.6.1 Command Awareness Tools Added to MCP{KrakenColors.RESET}")
