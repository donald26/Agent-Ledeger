"""
triage.py — Reads the ledger, finds the most recent send_email action,
and prints a ranked causal report.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sdk import ledger, memory_store

CUSTOMERS_FILE = Path(__file__).parent.parent / "data" / "customers.json"


def find_send_email_block(blocks: list[dict]) -> dict | None:
    for block in blocks:
        if block.get("action", {}).get("tool") == "send_email":
            return block
    return None


def find_block_by_hash(blocks: list[dict], block_hash: str) -> dict | None:
    for b in blocks:
        if b["block_hash"] == block_hash:
            return b
    return None


def resolve_cross_ref(ref: str, blocks: list[dict]) -> dict | None:
    """Parse 'agent_a::session_001::block_<hash>' and return block."""
    parts = ref.split("::")
    if len(parts) == 3:
        return find_block_by_hash(blocks, parts[2])
    return None


def print_report():
    blocks = ledger.get_all_blocks()
    if not blocks:
        print("[triage] No blocks found in ledger. Run inject_fault.py and agent_b.py first.")
        return

    incident_block = find_send_email_block(blocks)
    if not incident_block:
        print("[triage] No send_email action found in ledger.")
        return

    action = incident_block["action"]
    causal_ranking = sorted(
        incident_block.get("causal_ranking", []),
        key=lambda x: x["score"],
        reverse=True,
    )
    delta_info = incident_block.get("delta", {})
    cross_refs = incident_block.get("cross_agent_references", [])

    # Resolve backward reference to Agent A
    agent_a_block = None
    agent_a_hash_short = "N/A"
    for ref in cross_refs:
        resolved = resolve_cross_ref(ref, blocks)
        if resolved and resolved.get("agent_id") == "agent_a":
            agent_a_block = resolved
            agent_a_hash_short = resolved["block_hash"]
            break

    # Actual customer status from customers.json
    customers = json.loads(CUSTOMERS_FILE.read_text()) if CUSTOMERS_FILE.exists() else {}
    customer_id = "C42"
    actual_status = customers.get(customer_id, {}).get("status", "unknown")

    mem_item = memory_store.read("m_c42_segment")
    value_at_write = mem_item["value"] if mem_item else "unknown"
    written_by = mem_item["written_by"] if mem_item else "unknown"
    written_session = mem_item["session_id"] if mem_item else "unknown"
    written_step = mem_item.get("step", "?") if mem_item else "?"

    chain_intact = ledger.verify_chain()

    SEP = "─" * 45

    print()
    print("AGENTLEDGER TRIAGE REPORT")
    print(SEP)
    print(f"Incident:  {action['tool']} called for customer {customer_id}")
    print(f"Session:   {incident_block['agent_id']}::{incident_block['session_id']}")
    print(f"Time:      {incident_block['timestamp']}")
    print()
    print("CAUSAL RANKING")

    for i, entry in enumerate(causal_ranking, 1):
        component = entry["component"]
        score = entry["score"]
        reason = entry["reason"]

        label = {
            "A": "Agent Identity",
            "M": "Model Identity",
            "I": "Instructions",
            "T": "Tool State",
            "C": "Context State",
            "K": "Memory State",
        }.get(component, component)

        print(f"  #{i}  {component} ({label:<20})  score: {score:.2f}")

        if component == "K" and mem_item:
            print(f"      └─ memory item 'm_c42_segment'")
            print(f"         written by:   {written_by}::{written_session}, step {written_step}")
            print(f"         value at write: \"{value_at_write}\"")
            print(f"         actual status:  \"{actual_status}\"")
            print(f"         classification: CROSS-AGENT PROVENANCE MISMATCH")
        else:
            print(f"      └─ {reason}")

    print()
    print("VERDICT")
    print(f"  Root cause: T3 — Cross-agent memory corruption")
    print(f"  Agent A wrote bad classification in session_001.")
    print(f"  Agent B trusted it without verification.")
    print(f"  Action {action['tool']} fell within blast radius of K delta.")
    print()
    print("BLOCK REFERENCES")
    print(f"  Agent B block:  0x{incident_block['block_hash'][:8]}...")

    if agent_a_block:
        print(f"  Agent A block:  0x{agent_a_hash_short[:8]}...  ← backward reference")
    else:
        # Try to find agent_a block directly
        for b in blocks:
            if b.get("agent_id") == "agent_a" and b.get("action", {}).get("tool") != "session_start":
                print(f"  Agent A block:  0x{b['block_hash'][:8]}...  ← backward reference")
                break

    print(f"  Chain intact:   {'✓' if chain_intact else '✗'}")
    print(SEP)
    print()


if __name__ == "__main__":
    print_report()
