"""
DeskPilot - Session & Code History Persistence Manager
Automatically persists the active editor code (saved or pasted/unsaved), language,
and last stopped character/line position so DeskPilot restores work across restarts
and allows continuing directly from the last stopped line.
"""

import json
import hashlib
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import LOGS_DIR

HISTORY_FILE = LOGS_DIR / "session_history.json"
MAX_HISTORY_ITEMS = 25


class HistoryManager:
    """Manages active session recovery and chronological pasted/saved snippet history."""

    def __init__(self, history_path: Optional[Path] = None):
        self.history_path = Path(history_path) if history_path else HISTORY_FILE
        self.history_path.parent.mkdir(parents=True, exist_ok=True)
        self._state: Dict[str, Any] = self._load_raw()

    def _load_raw(self) -> Dict[str, Any]:
        if self.history_path.exists():
            try:
                data = json.loads(self.history_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    data.setdefault("active_session", None)
                    data.setdefault("items", [])
                    return data
            except Exception:
                pass
        return {"active_session": None, "items": []}

    def _flush(self) -> bool:
        try:
            self.history_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.history_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._state, indent=2), encoding="utf-8")
            tmp.replace(self.history_path)
            return True
        except Exception:
            return False

    @staticmethod
    def _code_digest(code: str) -> str:
        return hashlib.sha1((code or "").encode("utf-8", errors="replace")).hexdigest()[:16]

    @staticmethod
    def _now_display() -> str:
        return datetime.now().strftime("%Y-%m-%d %I:%M %p")

    def get_active_session(self) -> Optional[Dict[str, Any]]:
        """Return the last active editor session (even if pasted/unsaved)."""
        self._state = self._load_raw()
        sess = self._state.get("active_session")
        if isinstance(sess, dict) and sess.get("code"):
            return dict(sess)
        return None

    def get_history_items(self) -> List[Dict[str, Any]]:
        """Return saved/pasted history items sorted most-recent first."""
        self._state = self._load_raw()
        items = self._state.get("items", [])
        return [dict(item) for item in items if isinstance(item, dict) and item.get("code")]

    def save_session(
        self,
        code: str,
        filename: str = "untitled.py",
        language: str = "Python",
        last_stopped_char_index: Optional[int] = None,
        last_stopped_line: Optional[int] = None,
        is_saved: bool = False,
        record_in_history: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """
        Persist current active code and stopped checkpoint state,
        updating/inserting cleanly in session history when non-empty.
        """
        if not code or not code.strip():
            # Keep history items, clear active session only if intentionally emptied
            self._state["active_session"] = {
                "id": "",
                "filename": filename or "untitled.py",
                "language": language or "Python",
                "code": "",
                "last_stopped_char_index": 0,
                "last_stopped_line": None,
                "saved": bool(is_saved),
                "updated_at": self._now_display(),
            }
            self._flush()
            return None

        code_len = len(code)
        stopped_idx = max(0, int(last_stopped_char_index or 0))
        if stopped_idx >= code_len:
            stopped_idx = 0
            stopped_line = None
        else:
            stopped_line = int(last_stopped_line) if (stopped_idx > 0 and last_stopped_line) else (
                code[:stopped_idx].count("\n") + 1 if stopped_idx > 0 else None
            )

        digest = self._code_digest(code)
        prev_active = self._state.get("active_session") or {}
        same_digest = prev_active.get("digest") == digest
        entry_id = prev_active.get("id") if same_digest and prev_active.get("id") else str(uuid.uuid4())[:10]

        entry = {
            "id": entry_id,
            "digest": digest,
            "filename": filename or "untitled.py",
            "language": language or "Python",
            "code": code,
            "line_count": code.count("\n") + 1,
            "char_count": code_len,
            "last_stopped_char_index": stopped_idx,
            "last_stopped_line": stopped_line,
            "saved": bool(is_saved),
            "updated_at": self._now_display(),
        }
        self._state["active_session"] = entry

        if record_in_history:
            items: List[Dict[str, Any]] = [
                it for it in self._state.get("items", [])
                if isinstance(it, dict) and it.get("digest") != digest and it.get("id") != entry_id
            ]
            # Also replace an immediate previous unsaved draft if user is still pasting/editing the same file
            if items and not items[0].get("saved") and not is_saved and items[0].get("filename") == entry["filename"]:
                prev_code = items[0].get("code", "")
                if prev_code and (code.startswith(prev_code[:min(40, len(prev_code))]) or prev_code.startswith(code[:min(40, len(code))])):
                    items.pop(0)
            items.insert(0, dict(entry))
            self._state["items"] = items[:MAX_HISTORY_ITEMS]

        self._flush()
        return entry

    def update_stopped_position(
        self,
        code: str,
        filename: str,
        language: str,
        stopped_char_index: int,
        stopped_line: int,
    ) -> Optional[Dict[str, Any]]:
        """Persist exact stopped character/line position for the current code."""
        return self.save_session(
            code=code,
            filename=filename,
            language=language,
            last_stopped_char_index=stopped_char_index,
            last_stopped_line=stopped_line,
            is_saved=False,
            record_in_history=True,
        )

    def clear_stopped_position(self) -> None:
        """Clear stopped marker on active session and matching top history entry (e.g. on completion)."""
        active = self._state.get("active_session")
        if isinstance(active, dict):
            active["last_stopped_char_index"] = 0
            active["last_stopped_line"] = None
            digest = active.get("digest")
            for item in self._state.get("items", []):
                if isinstance(item, dict) and digest and item.get("digest") == digest:
                    item["last_stopped_char_index"] = 0
                    item["last_stopped_line"] = None
            self._flush()

    def delete_item(self, item_id: str) -> None:
        """Delete a single entry from snippet history."""
        self._state["items"] = [
            it for it in self._state.get("items", [])
            if isinstance(it, dict) and it.get("id") != item_id
        ]
        self._flush()

    def clear_history(self) -> None:
        """Clear stored snippet history items."""
        self._state["items"] = []
        self._flush()


history_manager = HistoryManager()
