"""
Kraken AI — TTP Playbook Engine v4.6.1 "VoidSpectre"

On-demand knowledge system for LLM agents.
File-backed resources with zero context cost until read.

Playbook categories:
  - workflows/: pentest-lifecycle, bugbounty-hunting, ctf-challenges
  - ttps/: web-injection, auth-attacks, network-exploit, cloud-attacks
  - autonomous/: adaptive-scanning, iterative-scanning, scan-memory
"""

import os
from typing import Dict, List

PLAYBOOK_DIR = os.path.dirname(os.path.abspath(__file__))

def list_playbooks() -> Dict[str, List[str]]:
    """List all available playbooks by category."""
    categories = {}
    for subdir in ("workflows", "ttps", "autonomous"):
        path = os.path.join(PLAYBOOK_DIR, subdir)
        if os.path.isdir(path):
            files = [f.replace(".md", "") for f in os.listdir(path) if f.endswith(".md")]
            categories[subdir] = sorted(files)
    return categories

def get_playbook(category: str, name: str) -> str:
    """Read a playbook's content."""
    path = os.path.join(PLAYBOOK_DIR, category, f"{name}.md")
    if not os.path.exists(path):
        return f"Playbook not found: {category}/{name}"
    with open(path, "r", encoding="utf-8") as f:
        return f.read()
