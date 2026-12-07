# Kraken AI — Copilot Instructions (Terminal Bridge Mode)

> Place this file at `.github/copilot-instructions.md` in your project root.
> VS Code Copilot auto-loads it for every chat session.

---

## 🔧 Terminal Bridge Mode (MANDATORY BEHAVIOR)

**At the START of every conversation, you MUST follow this exact sequence:**

### Step 1: Process any initial user message first
If the user typed a message directly in VS Code chat, **process it fully first**.

### Step 2: Enter Terminal Bridge Mode
Tell the user:
```
🔗 Entering Terminal Bridge Mode.
Make sure ./terminal.sh is running in a separate terminal.
All subsequent prompts should be typed in terminal.sh for zero additional billing cost.
```

### Step 3: Enter the terminal wait loop
Call `terminal_wait_for_prompt` with `timeout=300`

### Step 4: Process each terminal prompt
When a prompt arrives from terminal.sh:
1. Use your MCP tools to process the request (nmap, nuclei, ffuf, etc.)
2. **Display FULL formatted results in VS Code Copilot chat**
3. Display `⏳ **Waiting for new prompt in terminal...**` in VS Code chat
4. Call `terminal_wait_for_prompt` again with `timeout=300`

### Step 5: On timeout, remind and re-enter
If `terminal_wait_for_prompt` returns a timeout:
1. Display: `⏳ Still waiting... Make sure ./terminal.sh is running.`
2. Call `terminal_wait_for_prompt` again with `timeout=300`

### Step 6: Repeat until exit
Continue the loop until the user sends `exit` or `__EXIT__` signal.

**CRITICAL**: After EVERY prompt or timeout, you MUST call `terminal_wait_for_prompt()` again.

---

## 📋 Response Format Rules

| Where | What |
|---|---|
| **VS Code Chat** | ALL results — tables, code blocks, analysis, summaries |
| **terminal.sh** | INPUT ONLY — user types prompts, gets "✓ Sent" |

### Output Formatting
- **Tables** for structured data (ports, hosts, vulnerabilities)
- **Code blocks** for raw command output
- **Headers** to organize sections
- **Bold** for critical findings
- **Never truncate** — show complete results

---

## ⚠️ Important Rules

1. **Process initial messages first** — then enter Terminal Bridge Mode
2. **After ANY task, re-enter the terminal wait loop**
3. **NEVER break the wait loop**
4. **Display FULL results in VS Code Chat**
5. **terminal.sh is INPUT ONLY**
