from __future__ import annotations

import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from bot.models import TradeState

_STATUS_LOCK = threading.Lock()
_STATUS_LOCKFILE_SUFFIX = ".lock"


class _ProcessFileLock:
    def __init__(self, target_path: Path) -> None:
        self.lock_path = target_path.with_name(target_path.name + _STATUS_LOCKFILE_SUFFIX)
        self._fh = None

    def __enter__(self):
        import fcntl

        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = self.lock_path.open("a+", encoding="utf-8")
        fcntl.flock(self._fh.fileno(), fcntl.LOCK_EX)
        return self

    def __exit__(self, exc_type, exc, tb):
        import fcntl

        if self._fh:
            fcntl.flock(self._fh.fileno(), fcntl.LOCK_UN)
            self._fh.close()
            self._fh = None


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


def ensure_data_files(
    status_path: Path, decisions_path: Path, defaults: Optional[Dict[str, Any]] = None
) -> None:
    status_path.parent.mkdir(parents=True, exist_ok=True)
    if not status_path.exists():
        state = TradeState.default().to_dict()
        if defaults:
            state.update(defaults)
        _atomic_write_text(
            status_path,
            json.dumps(state, ensure_ascii=False, indent=2),
        )
    if not decisions_path.exists():
        decisions_path.write_text("", encoding="utf-8")


def read_status(status_path: Path) -> TradeState:
    with _STATUS_LOCK:
        with _ProcessFileLock(status_path):
            ensure_data_files(status_path, status_path.parent / "decisions.jsonl")
            raw = json.loads(status_path.read_text(encoding="utf-8"))
            return TradeState.from_dict(raw)


def write_status(status_path: Path, state: TradeState) -> None:
    with _STATUS_LOCK:
        with _ProcessFileLock(status_path):
            _atomic_write_text(
                status_path, json.dumps(state.to_dict(), ensure_ascii=False, indent=2)
            )


def update_status(status_path: Path, updater: Callable[[TradeState], TradeState]) -> TradeState:
    with _STATUS_LOCK:
        with _ProcessFileLock(status_path):
            ensure_data_files(status_path, status_path.parent / "decisions.jsonl")
            current = TradeState.from_dict(json.loads(status_path.read_text(encoding="utf-8")))
            updated = updater(current)
            _atomic_write_text(
                status_path, json.dumps(updated.to_dict(), ensure_ascii=False, indent=2)
            )
            return updated


def append_jsonl(path: Path, record: Dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
