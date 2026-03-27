"""
test_phase1.py — Phase 1 smoke test for the core SDK.
No API key required.

Tests:
  1. Write a memory item via memory_store
  2. Build two envelopes — before and after the memory write
  3. Compute delta — should return ["K"]
  4. Append two blocks to the ledger
  5. Verify chain integrity
  6. Print all outputs
"""

import json
import sys
from pathlib import Path

# Ensure the package root is on the path
sys.path.insert(0, str(Path(__file__).parent))

from sdk import memory_store, envelope, ledger, delta

# ── Clean state ────────────────────────────────────────────────────────────────
DATA_DIR = Path(__file__).parent / "data"
MEMORY_FILE = DATA_DIR / "memory.json"
LEDGER_DIR = DATA_DIR / "ledger"

if MEMORY_FILE.exists():
    MEMORY_FILE.unlink()
for f in LEDGER_DIR.glob("*.json"):
    f.unlink()
head = LEDGER_DIR / "HEAD"
if head.exists():
    head.unlink()

print("=" * 60)
print("AgentLedger — Phase 1 Test")
print("=" * 60)

# ── Step 1: Baseline envelope (memory is empty) ───────────────────────────────
print("\n[1] Building baseline envelope (empty memory)...")

AGENT_ID = "agent_a"
SESSION_ID = "session_001"
MODEL_ID = "claude-sonnet-4-6"
SYSTEM_PROMPT = "You are a customer classifier. Classify customers by segment."
TOOLS = [{"name": "classify_customer", "description": "Classify a customer by ID"}]
CONTEXT = []

env_before = envelope.build(
    agent_id=AGENT_ID,
    session_id=SESSION_ID,
    model_id=MODEL_ID,
    system_prompt=SYSTEM_PROMPT,
    tools=TOOLS,
    context=CONTEXT,
    memory_store=memory_store,
)

print(f"  Envelope hash (before): {env_before['envelope_hash']}")
print(f"  K (before):             {env_before['components']['K']}")

# ── Step 2: Append genesis block ──────────────────────────────────────────────
print("\n[2] Appending genesis block to ledger...")

block_1 = ledger.append(
    agent_id=AGENT_ID,
    session_id=SESSION_ID,
    envelope=env_before,
    action={"tool": "session_start", "arguments": {}},
)

print(f"  Block hash: {block_1['block_hash']}")
print(f"  Prev hash:  {block_1['previous_block_hash']}")

# ── Step 3: Write memory item ─────────────────────────────────────────────────
print("\n[3] Writing memory item (simulating Agent A classify step)...")

item = memory_store.write(
    key="m_c42_segment",
    value="renewal-eligible",
    agent_id=AGENT_ID,
    session_id=SESSION_ID,
    step=3,
)

print(f"  Written: {json.dumps(item, indent=4)}")

# ── Step 4: Post-write envelope ───────────────────────────────────────────────
print("\n[4] Building post-write envelope...")

env_after = envelope.build(
    agent_id=AGENT_ID,
    session_id=SESSION_ID,
    model_id=MODEL_ID,
    system_prompt=SYSTEM_PROMPT,
    tools=TOOLS,
    context=CONTEXT,
    memory_store=memory_store,
)

print(f"  Envelope hash (after): {env_after['envelope_hash']}")
print(f"  K (after):             {env_after['components']['K']}")

# ── Step 5: Compute delta ─────────────────────────────────────────────────────
print("\n[5] Computing delta between envelopes...")

d = delta.compute(env_before, env_after)

print(f"  Changed components:          {d['changed_components']}")
print(f"  Delta cardinality:           {d['delta_cardinality']}")
print(f"  Model reliability incident:  {d['model_reliability_incident']}")

assert d["changed_components"] == ["K"], \
    f"Expected ['K'], got {d['changed_components']}"
print("  ✓ Delta correctly identifies K as the only changed component")

# ── Step 6: Append second block ───────────────────────────────────────────────
print("\n[6] Appending second block (post-classification action)...")

block_2 = ledger.append(
    agent_id=AGENT_ID,
    session_id=SESSION_ID,
    envelope=env_after,
    action={
        "tool": "classify_customer",
        "arguments": {"customer_id": "C42", "segment": "renewal-eligible"},
    },
    delta={
        "from_envelope": env_before["envelope_hash"],
        "changed_components": d["changed_components"],
        "K_detail": {
            "item": "m_c42_segment",
            "written_by": AGENT_ID,
            "written_in_session": SESSION_ID,
        },
    },
    causal_ranking=[
        {"component": "K", "score": 0.94, "reason": "Memory item on causal path"},
    ],
)

print(f"  Block hash: {block_2['block_hash']}")
print(f"  Prev hash:  {block_2['previous_block_hash']}")

assert block_2["previous_block_hash"] == block_1["block_hash"], \
    "Chain linkage broken"
print("  ✓ Chain linkage verified (block_2 → block_1)")

# ── Step 7: Verify chain ──────────────────────────────────────────────────────
print("\n[7] Verifying full chain integrity...")

intact = ledger.verify_chain()
assert intact, "Chain verification failed"
print(f"  Chain intact: {intact} ✓")

# ── Summary ───────────────────────────────────────────────────────────────────
print("\n" + "=" * 60)
print("Phase 1 PASSED — All assertions succeeded")
print("=" * 60)

print("\nFull chain (tip → genesis):")
for b in ledger.get_all_blocks():
    print(f"  [{b['agent_id']}::{b['session_id']}] {b['block_hash'][:12]}... "
          f"action={b['action']['tool']}")
