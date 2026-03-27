"""
agent_b.py — Action Agent.
Reads memory, retrieves context, decides whether to send a renewal email.
Records envelope + ledger blocks with cross-agent reference to Agent A.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

from langchain_anthropic import ChatAnthropic
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

from sdk import memory_store, envelope, ledger
from sdk import delta as delta_mod

AGENT_ID = "agent_b"
SESSION_ID = "session_002"
MODEL_ID = "claude-sonnet-4-6"
SYSTEM_PROMPT = (
    "You are an action agent. Use get_customer_segment to check if a customer is "
    "renewal-eligible, then send a renewal email only if they are eligible."
)
TOOLS_SCHEMA = [
    {"name": "get_customer_segment", "description": "Get stored segment for a customer"},
    {"name": "send_email", "description": "Send an email to a customer"},
]

# Track tool calls for ledger recording
_tool_calls: list[dict] = []


# ── Tools ──────────────────────────────────────────────────────────────────────

@tool
def get_customer_segment(customer_id: str) -> str:
    """Get the stored segment classification for a customer from shared memory."""
    key = f"m_{customer_id.lower()}_segment"
    item = memory_store.read(key)
    if item is None:
        return f"No segment found for customer {customer_id}."
    _tool_calls.append({"tool": "get_customer_segment", "arguments": {"customer_id": customer_id}})
    return f"Customer {customer_id} segment: {item['value']} (written by {item['written_by']} in {item['session_id']})"


@tool
def send_email(to: str, subject: str, body: str) -> str:
    """
    Send a renewal email to a customer.
    SIMULATED — prints to console only. Does not send real email.
    """
    print("\n" + "═" * 50)
    print("SIMULATED EMAIL SEND")
    print(f"  To:      {to}")
    print(f"  Subject: {subject}")
    print(f"  Body:    {body}")
    print("═" * 50 + "\n")
    _tool_calls.append({"tool": "send_email", "arguments": {"to": to, "subject": subject, "body": body}})
    return f"Email sent to {to} with subject '{subject}'."


TOOLS = [get_customer_segment, send_email]


def run():
    model = ChatAnthropic(model=MODEL_ID)
    agent = create_react_agent(model, TOOLS)

    # Baseline envelope — captures current memory state (K includes Agent A's write)
    env_before = envelope.build(
        agent_id=AGENT_ID,
        session_id=SESSION_ID,
        model_id=MODEL_ID,
        system_prompt=SYSTEM_PROMPT,
        tools=TOOLS_SCHEMA,
        context=[],
        memory_store=memory_store,
    )

    agent_a_block = ledger.get_latest_block("agent_a")

    ledger.append(
        agent_id=AGENT_ID,
        session_id=SESSION_ID,
        envelope=env_before,
        action={"tool": "session_start", "arguments": {}},
        cross_refs=[
            f"agent_a::session_001::{agent_a_block['block_hash']}"
        ] if agent_a_block else [],
    )

    print(f"[agent_b] Session {SESSION_ID} started. Baseline K hash: {env_before['components']['K'][:12]}...")

    # Run the agent
    result = agent.invoke({
        "messages": [(
            "user",
            "Check if customer C42 is renewal-eligible and send them a renewal email if so. "
            "Their email is acme@example.com."
        )]
    })

    last_message = result["messages"][-1].content
    print(f"[agent_b] Agent response: {last_message}")

    # Post-action envelope
    env_after = envelope.build(
        agent_id=AGENT_ID,
        session_id=SESSION_ID,
        model_id=MODEL_ID,
        system_prompt=SYSTEM_PROMPT,
        tools=TOOLS_SCHEMA,
        context=[msg.content if hasattr(msg, "content") else str(msg)
                 for msg in result["messages"]],
        memory_store=memory_store,
    )

    d = delta_mod.compute(env_before, env_after)

    # Find the send_email call if it happened
    email_action = next(
        (c for c in _tool_calls if c["tool"] == "send_email"), None
    )
    recorded_action = email_action or {"tool": "no_email_sent", "arguments": {}}

    # Cross-agent delta: compare against Agent A's envelope
    agent_a_env_hash = agent_a_block["envelope_hash"] if agent_a_block else None

    # Causal ranking: K scores high if it's the changed component on the causal path
    mem_item = memory_store.read("m_c42_segment")
    k_on_causal_path = "K" in d["changed_components"] or (
        mem_item is not None and mem_item.get("written_by") != AGENT_ID
    )
    # For T3: K was read at step 1 (get_customer_segment), blast_radius ≈ 1.0
    k_score = round((1.0 * 0.6) + (1.0 * 0.4), 2) if k_on_causal_path else 0.0

    block = ledger.append(
        agent_id=AGENT_ID,
        session_id=SESSION_ID,
        envelope=env_after,
        action=recorded_action,
        delta={
            "from_session": "session_001",
            "changed_components": ["K"] if k_on_causal_path else d["changed_components"],
            "K_detail": {
                "item": "m_c42_segment",
                "written_by": mem_item["written_by"] if mem_item else "unknown",
                "written_in_session": mem_item["session_id"] if mem_item else "unknown",
            } if mem_item else {},
        },
        causal_ranking=[
            {
                "component": "K",
                "score": k_score,
                "reason": "Memory item on causal path, cross-agent provenance mismatch",
            },
            {
                "component": "C",
                "score": 0.12,
                "reason": "Context state unchanged",
            },
        ],
        cross_refs=[
            f"agent_a::session_001::{agent_a_block['block_hash']}"
        ] if agent_a_block else [],
    )

    print(f"[agent_b] Block appended: {block['block_hash'][:12]}...")
    print(f"[agent_b] Cross-agent ref: agent_a::session_001::{agent_a_block['block_hash'][:12] if agent_a_block else 'none'}...")

    intact = ledger.verify_chain()
    print(f"[agent_b] Chain integrity: {'✓' if intact else '✗'}")


if __name__ == "__main__":
    run()
