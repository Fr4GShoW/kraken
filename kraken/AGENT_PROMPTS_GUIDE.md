# Kraken AI v8.7 "ContextGuard" - Agent Prompts Guide

## Overview

The `core/agent_prompts.py` file contains system prompts that define how the AI behaves in different modes. These prompts include critical memory/context instructions that ensure the AI never forgets credentials, requirements, or important context.

## Available Prompts

| Prompt | Use Case |
|--------|----------|
| `PENTESTER_SYSTEM_PROMPT` | Full penetration testing with methodology |
| `DEV_SYSTEM_PROMPT` | Security-focused development assistance |
| `CTF_SYSTEM_PROMPT` | Capture The Flag competitions |
| `RECON_SYSTEM_PROMPT` | Pure reconnaissance/OSINT |
| `MEMORY_CONTEXT_BLOCK` | Memory instructions (included in all prompts) |

## How to Use

### Method 1: Load at Session Start (Recommended)

When starting a new chat session, load the appropriate prompt:

```python
from core.agent_prompts import PENTESTER_SYSTEM_PROMPT

# Use as system message
system_message = PENTESTER_SYSTEM_PROMPT
```

### Method 2: Use with Pentester File

The `pentester` file in the root directory is a user-customizable prompt:

```bash
# View/edit the pentester prompt
cat pentester
nano pentester
```

You can combine the base prompt with user-specific instructions:

```python
from core.agent_prompts import PENTESTER_SYSTEM_PROMPT

# Load user's custom additions
with open('pentester', 'r') as f:
    user_prompt = f.read()

# Combine them
full_prompt = PENTESTER_SYSTEM_PROMPT + "\n\n" + user_prompt
```

### Method 3: Dynamic Mode Switching

Switch modes during a session:

```python
from core.agent_prompts import (
    PENTESTER_SYSTEM_PROMPT,
    DEV_SYSTEM_PROMPT,
    CTF_SYSTEM_PROMPT,
    RECON_SYSTEM_PROMPT
)

# Select based on user request
modes = {
    'pentest': PENTESTER_SYSTEM_PROMPT,
    'dev': DEV_SYSTEM_PROMPT,
    'ctf': CTF_SYSTEM_PROMPT,
    'recon': RECON_SYSTEM_PROMPT
}

current_prompt = modes.get(user_mode, PENTESTER_SYSTEM_PROMPT)
```

## Memory Context Block

The `MEMORY_CONTEXT_BLOCK` is automatically included in all prompts. It instructs the AI to:

### 1. Check Credentials Before Asking

```
⚠️ BEFORE asking the user for credentials, ALWAYS check if they're stored:
1. Call memory_get_credential(resource="target_name") 
2. If credentials found → USE THEM, don't ask!
3. If NOT found → Then ask the user
```

### 2. Store New Credentials Immediately

```python
memory_store_credential(
    resource="target.example.com",
    credential_type="password",  # or: api_key, token, ssh_key
    username="admin",
    password="secret123"
)
```

### 3. Track Requirements

```python
memory_add_requirement(
    title="Scan all ports",
    description="Full port scan on target with service detection",
    priority="high"
)
```

### 4. Periodic Context Refresh

Every 5-10 interactions, the AI should call:
```python
memory_refresh_and_remind()
```

This returns a summary of all stored credentials, requirements, and clarifications.

## Customizing Prompts

### Adding Custom Instructions

Edit `core/agent_prompts.py`:

```python
CUSTOM_ADDITION = """
## Custom Rules for This Engagement

- Always check scope.txt before scanning
- Log all findings to findings.md
- Use stealth mode (-T2) for all nmap scans
"""

PENTESTER_SYSTEM_PROMPT = f"""
{BASE_PROMPT}
{MEMORY_CONTEXT_BLOCK}
{CUSTOM_ADDITION}
"""
```

### Per-Session Customization

Use the `pentester` file for session-specific additions without modifying code:

```bash
# pentester file contents:
## Current Engagement: ACME Corp

Authorized Scope:
- 10.0.0.0/24
- *.acme.com

Out of Scope:
- Production databases
- CEO's workstation

Credentials Provided:
- SSH: admin / Acme2024!
- Web: pentest / Testing123
```

## VS Code Integration

When using with VS Code/Windsurf via MCP:

1. The system prompt is set when `kraken_mcp.py` connects
2. Memory functions are available as MCP tools
3. Context persists across chat sessions (stored in `memory/` directory)

## Best Practices

1. **Always start with context check**: Begin sessions with `memory_get_context()`
2. **Store credentials immediately**: Don't wait - store them as soon as user provides them
3. **Use specific resource names**: "target.acme.com:22" is better than "SSH server"
4. **Track requirements**: Break down complex tasks into tracked requirements
5. **Periodic refresh**: Call `memory_refresh_and_remind()` every few interactions

## Troubleshooting

### AI Keeps Asking for Stored Credentials

The AI might not be following the MEMORY_CONTEXT_BLOCK instructions. Remind it:
```
"Before asking for credentials, check memory first using memory_get_credential()"
```

### Context Lost Between Sessions

Verify the `memory/` directory exists and has:
- `credentials.json` (or `.enc` for encrypted)
- `requirements.json`
- `clarifications.json`

### Prompt Too Long

If the combined prompt exceeds token limits:
1. Use `MEMORY_CONTEXT_BLOCK` separately 
2. Summarize the base prompt
3. Load only relevant sections

## Quick Reference

```python
# Import all prompts
from core.agent_prompts import (
    DEV_SYSTEM_PROMPT,
    PENTESTER_SYSTEM_PROMPT,
    CTF_SYSTEM_PROMPT,
    RECON_SYSTEM_PROMPT,
    MEMORY_CONTEXT_BLOCK
)

# Memory functions (MCP extension)
memory_store_credential(resource, credential_type, username, password)
memory_get_credential(resource)
memory_check_before_asking(resource)  # v8.7 NEW
memory_add_requirement(title, description, priority)
memory_get_context()
memory_refresh_and_remind()
```
