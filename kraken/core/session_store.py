"""
Kraken AI — Session Store v4.6.1 "VoidSpectre"

JSON file persistence for scan sessions with checkpoint/resume support.
"""

import json
import logging
import os
import time
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

ACTIVE_DIR = "active"
COMPLETED_DIR = "completed"
CHECKPOINT_DIR = "checkpoints"


class SessionStore:
    """Disk-backed session persistence."""

    def __init__(self, data_dir: str) -> None:
        self._base = os.path.join(data_dir, "scan_sessions")
        self._active_dir = os.path.join(self._base, ACTIVE_DIR)
        self._completed_dir = os.path.join(self._base, COMPLETED_DIR)
        self._checkpoint_dir = os.path.join(self._base, CHECKPOINT_DIR)
        for d in (self._active_dir, self._completed_dir, self._checkpoint_dir):
            os.makedirs(d, exist_ok=True)

    def save(self, session_id: str, data: Dict[str, Any]) -> bool:
        path = os.path.join(self._active_dir, f"{session_id}.json")
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, default=str)
            return True
        except (OSError, TypeError) as e:
            logger.error(f"Failed to save session {session_id}: {e}")
            return False

    def load(self, session_id: str) -> Optional[Dict[str, Any]]:
        path = os.path.join(self._active_dir, f"{session_id}.json")
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return None

    def delete(self, session_id: str) -> bool:
        path = os.path.join(self._active_dir, f"{session_id}.json")
        try:
            if os.path.exists(path):
                os.remove(path)
            return True
        except OSError:
            return False

    def load_all_active(self) -> List[Dict[str, Any]]:
        sessions = []
        if not os.path.isdir(self._active_dir):
            return sessions
        for fname in os.listdir(self._active_dir):
            if not fname.endswith(".json"):
                continue
            path = os.path.join(self._active_dir, fname)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    sessions.append(json.load(f))
            except (json.JSONDecodeError, OSError):
                continue
        return sessions

    def archive(self, session_id: str, data: Dict[str, Any]) -> bool:
        data["completed_at"] = time.time()
        path = os.path.join(self._completed_dir, f"{session_id}.json")
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, default=str)
            self.delete(session_id)
            return True
        except (OSError, TypeError):
            return False

    def list_completed(self) -> List[Dict[str, Any]]:
        results = []
        if not os.path.isdir(self._completed_dir):
            return results
        for fname in os.listdir(self._completed_dir):
            if not fname.endswith(".json"):
                continue
            path = os.path.join(self._completed_dir, fname)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                results.append({
                    "session_id": data.get("session_id"),
                    "target": data.get("target"),
                    "total_findings": data.get("total_findings", 0),
                    "completed_at": data.get("completed_at"),
                })
            except (json.JSONDecodeError, OSError):
                continue
        return results

    def load_completed(self, session_id: str) -> Optional[Dict[str, Any]]:
        path = os.path.join(self._completed_dir, f"{session_id}.json")
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return None

    def checkpoint(self, session_id: str, data: Dict[str, Any]) -> bool:
        data["checkpoint_at"] = time.time()
        path = os.path.join(self._checkpoint_dir, f"{session_id}.json")
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, default=str)
            return True
        except (OSError, TypeError):
            return False

    def resume_checkpoint(self, session_id: str) -> Optional[Dict[str, Any]]:
        path = os.path.join(self._checkpoint_dir, f"{session_id}.json")
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return None
