"""
ledger.py — Append-only block store with SHA-256 chaining.
Each block is written as data/ledger/<block_hash>.json.
Chain order is maintained in data/ledger/HEAD (latest block hash).
"""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

LEDGER_DIR = Path(__file__).parent.parent / "data" / "ledger"
HEAD_FILE = LEDGER_DIR / "HEAD"


def _canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True).encode()


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_head() -> str | None:
    if HEAD_FILE.exists():
        h = HEAD_FILE.read_text().strip()
        return h if h else None
    return None


def _write_head(block_hash: str) -> None:
    HEAD_FILE.write_text(block_hash)


def _block_path(block_hash: str) -> Path:
    return LEDGER_DIR / f"{block_hash}.json"


def _load_block(block_hash: str) -> dict | None:
    p = _block_path(block_hash)
    if p.exists():
        return json.loads(p.read_text())
    return None


def append(
    agent_id: str,
    session_id: str,
    envelope: dict,
    action: dict,
    delta: dict | None = None,
    causal_ranking: list | None = None,
    cross_refs: list | None = None,
) -> dict:
    """
    Append a block to the ledger.

    Returns the written block dict.
    """
    LEDGER_DIR.mkdir(parents=True, exist_ok=True)

    previous_hash = _read_head()

    block_body = {
        "previous_block_hash": previous_hash,
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "agent_id": agent_id,
        "session_id": session_id,
        "envelope_hash": envelope["envelope_hash"],
        "envelope_components": envelope["components"],
        "action": action,
        "delta": delta or {},
        "causal_ranking": causal_ranking or [],
        "cross_agent_references": cross_refs or [],
    }

    block_hash = _sha256(_canonical(block_body))
    block = {"block_hash": block_hash, **block_body}

    _block_path(block_hash).write_text(json.dumps(block, indent=2))
    _write_head(block_hash)

    return block


def verify_chain() -> bool:
    """
    Re-hash every block from genesis to HEAD and verify SHA-256 linkage.
    Returns True if the chain is intact.
    """
    tip = _read_head()
    if tip is None:
        return True  # empty chain is valid

    chain = []
    current_hash = tip
    visited = set()

    while current_hash:
        if current_hash in visited:
            print(f"[verify_chain] Cycle detected at {current_hash}")
            return False
        visited.add(current_hash)

        block = _load_block(current_hash)
        if block is None:
            print(f"[verify_chain] Missing block: {current_hash}")
            return False

        chain.append(block)
        current_hash = block.get("previous_block_hash")

    # Verify each block's hash
    for block in chain:
        stored_hash = block["block_hash"]
        body = {k: v for k, v in block.items() if k != "block_hash"}
        recomputed = _sha256(_canonical(body))
        if recomputed != stored_hash:
            print(f"[verify_chain] Hash mismatch on block {stored_hash}")
            return False

    return True


def get_latest_block(agent_id: str) -> dict | None:
    """Return the most recent block written by agent_id, or None."""
    tip = _read_head()
    if tip is None:
        return None

    current_hash = tip
    visited = set()

    while current_hash:
        if current_hash in visited:
            break
        visited.add(current_hash)

        block = _load_block(current_hash)
        if block is None:
            break
        if block.get("agent_id") == agent_id:
            return block
        current_hash = block.get("previous_block_hash")

    return None


def get_all_blocks() -> list[dict]:
    """Return all blocks in reverse chronological order (tip → genesis)."""
    tip = _read_head()
    if tip is None:
        return []

    blocks = []
    current_hash = tip
    visited = set()

    while current_hash:
        if current_hash in visited:
            break
        visited.add(current_hash)
        block = _load_block(current_hash)
        if block is None:
            break
        blocks.append(block)
        current_hash = block.get("previous_block_hash")

    return blocks
