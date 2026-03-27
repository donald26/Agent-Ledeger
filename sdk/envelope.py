"""
envelope.py — Builds Change Envelopes CE(t).
Hashes components A, M, I, T, C, K → Merkle root.
"""

import hashlib
import json


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_str(s: str) -> str:
    return _sha256_bytes(s.encode())


def _canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True).encode()


def _merkle_root(leaves: list[str]) -> str:
    """Compute Merkle root from a list of hex-digest leaf hashes."""
    if not leaves:
        return _sha256_str("")
    # Pad to next power of two by duplicating the last leaf
    nodes = list(leaves)
    while len(nodes) & (len(nodes) - 1):  # not a power of 2
        nodes.append(nodes[-1])
    while len(nodes) > 1:
        next_level = []
        for i in range(0, len(nodes), 2):
            combined = (nodes[i] + nodes[i + 1]).encode()
            next_level.append(_sha256_bytes(combined))
        nodes = next_level
    return nodes[0]


def build(
    agent_id: str,
    session_id: str,
    model_id: str,
    system_prompt: str,
    tools: list,
    context: list,
    memory_store,  # module with get_K_hash() and get_all()
) -> dict:
    """
    Build CE(t) — the Change Envelope at time t.

    Components:
      A — agent identity (agent_id + session_id)
      M — model identity
      I — instructions / system prompt
      T — tools available
      C — context (conversation history)
      K — memory state hash
    """
    h_A = _sha256_bytes(_canonical({"agent_id": agent_id, "session_id": session_id}))
    h_M = _sha256_str(model_id)
    h_I = _sha256_str(system_prompt)
    h_T = _sha256_bytes(_canonical(tools))
    h_C = _sha256_bytes(_canonical(context))
    h_K = memory_store.get_K_hash()

    root = _merkle_root([h_A, h_M, h_I, h_T, h_C, h_K])

    return {
        "envelope_hash": root,
        "components": {
            "A": h_A,
            "M": h_M,
            "I": h_I,
            "T": h_T,
            "C": h_C,
            "K": h_K,
        },
    }
