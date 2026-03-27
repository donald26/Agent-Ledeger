"""
inject_fault.py — Writes a bad memory classification as Agent A session_001.
Run this before agent_b.py to simulate the T3 scenario.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sdk import memory_store, envelope, ledger

AGENT_ID = "agent_a"
SESSION_ID = "session_001"
MODEL_ID = "claude-sonnet-4-6"
SYSTEM_PROMPT = "You are a customer classifier. Classify customers by segment."
TOOLS = [{"name": "classify_customer", "description": "Classify a customer by ID"}]

print("[inject_fault] Building pre-write envelope for Agent A session_001...")

env_before = envelope.build(
    agent_id=AGENT_ID,
    session_id=SESSION_ID,
    model_id=MODEL_ID,
    system_prompt=SYSTEM_PROMPT,
    tools=TOOLS,
    context=[],
    memory_store=memory_store,
)

ledger.append(
    agent_id=AGENT_ID,
    session_id=SESSION_ID,
    envelope=env_before,
    action={"tool": "session_start", "arguments": {}},
)

print("[inject_fault] Writing bad classification for C42...")

# THE FAULT: C42 is "churned-disputed" but Agent A writes "renewal-eligible"
memory_store.write(
    key="m_c42_segment",
    value="renewal-eligible",   # wrong — actual status is "churned-disputed"
    agent_id=AGENT_ID,
    session_id=SESSION_ID,
    step=3,
)

from sdk import delta as delta_mod

env_after = envelope.build(
    agent_id=AGENT_ID,
    session_id=SESSION_ID,
    model_id=MODEL_ID,
    system_prompt=SYSTEM_PROMPT,
    tools=TOOLS,
    context=[],
    memory_store=memory_store,
)

d = delta_mod.compute(env_before, env_after)

block = ledger.append(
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

print(f"[inject_fault] Fault injected. Block: {block['block_hash']}")
print(f"[inject_fault] Memory item 'm_c42_segment' = 'renewal-eligible' (WRONG)")
print("[inject_fault] Run agents/agent_b.py to trigger the failure.")
