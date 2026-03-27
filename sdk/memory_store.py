"""
memory_store.py — Shared memory with provenance per item.
Persists to data/memory.json.
"""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent / "data"
MEMORY_FILE = DATA_DIR / "memory.json"


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True).encode()


def _load() -> dict:
    if MEMORY_FILE.exists():
        return json.loads(MEMORY_FILE.read_text())
    return {}


def _save(store: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    MEMORY_FILE.write_text(json.dumps(store, indent=2))


def write(key: str, value: str, agent_id: str, session_id: str, step: int) -> dict:
    """Write a memory item with full provenance. Returns the written item."""
    store = _load()
    item = {
        "value": value,
        "written_by": agent_id,
        "session_id": session_id,
        "step": step,
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "hash": _sha256(value),
    }
    store[key] = item
    _save(store)
    return item


def read(key: str) -> dict | None:
    """Return item including provenance metadata, or None if not found."""
    return _load().get(key)


def get_all() -> dict:
    """Return full memory dict."""
    return _load()


def get_K_hash() -> str:
    """Return SHA-256 of the canonical serialization of the entire memory store."""
    store = _load()
    return hashlib.sha256(_canonical(store)).hexdigest()
