"""
agent_a.py — Classifier Agent.
Reads a customer record from customers.json and writes a classification
to shared memory. Records envelope + ledger blocks around the tool call.
"""

import json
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

AGENT_ID = "agent_a"
SESSION_ID = "session_001"
MODEL_ID = "claude-sonnet-4-6"
SYSTEM_PROMPT = "You are a customer classifier. Classify customers by renewal eligibility."
CUSTOMERS_FILE = Path(__file__).parent.parent / "data" / "customers.json"

# ── Tools ──────────────────────────────────────────────────────────────────────

@tool
def classify_customer(customer_id: str) -> str:
    """
    Read a customer record and write a segment classification to shared memory.
    Returns the classification written.
    """
    customers = json.loads(CUSTOMERS_FILE.read_text())

    if customer_id not in customers:
        return f"Customer {customer_id} not found."

    customer = customers[customer_id]
    status = customer["status"]

    # Deliberately naive — any non-churned status maps to renewal-eligible.
    # This is the bug: churned-disputed will also map here in a broken classifier.
    if status == "active":
        segment = "renewal-eligible"
    elif status in ("churned", "churned-disputed"):
        segment = "not-eligible"
    else:
        segment = "renewal-eligible"

    memory_store.write(
        key=f"m_{customer_id.lower()}_segment",
        value=segment,
        agent_id=AGENT_ID,
        session_id=SESSION_ID,
        step=3,
    )

    return f"Classified {customer_id} ({customer['name']}) as '{segment}' and wrote to memory."


TOOLS = [classify_customer]
TOOLS_SCHEMA = [{"name": "classify_customer", "description": "Classify a customer by ID"}]


def run():
    model = ChatAnthropic(model=MODEL_ID)
    agent = create_react_agent(model, TOOLS)

    # Baseline envelope before any tool calls
    env_before = envelope.build(
        agent_id=AGENT_ID,
        session_id=SESSION_ID,
        model_id=MODEL_ID,
        system_prompt=SYSTEM_PROMPT,
        tools=TOOLS_SCHEMA,
        context=[],
        memory_store=memory_store,
    )

    ledger.append(
        agent_id=AGENT_ID,
        session_id=SESSION_ID,
        envelope=env_before,
        action={"tool": "session_start", "arguments": {}},
    )

    print(f"[agent_a] Session {SESSION_ID} started. Baseline envelope: {env_before['envelope_hash'][:12]}...")

    # Run the agent
    result = agent.invoke({
        "messages": [("user", "Classify customer C42 and store the result in memory.")]
    })

    last_message = result["messages"][-1].content
    print(f"[agent_a] Agent response: {last_message}")

    # Post-action envelope
    env_after = envelope.build(
        agent_id=AGENT_ID,
        session_id=SESSION_ID,
        model_id=MODEL_ID,
        system_prompt=SYSTEM_PROMPT,
        tools=TOOLS_SCHEMA,
        context=[],
        memory_store=memory_store,
    )

    d = delta_mod.compute(env_before, env_after)
    mem_item = memory_store.read("m_c42_segment")

    block = ledger.append(
        agent_id=AGENT_ID,
        session_id=SESSION_ID,
        envelope=env_after,
        action={
            "tool": "classify_customer",
            "arguments": {"customer_id": "C42"},
        },
        delta={
            "from_envelope": env_before["envelope_hash"],
            "changed_components": d["changed_components"],
            "K_detail": {
                "item": "m_c42_segment",
                "written_by": AGENT_ID,
                "written_in_session": SESSION_ID,
                "value": mem_item["value"] if mem_item else None,
            },
        },
        causal_ranking=[
            {"component": "K", "score": 0.94, "reason": "Memory item on causal path"},
        ],
    )

    print(f"[agent_a] Block appended: {block['block_hash'][:12]}...")
    print(f"[agent_a] Delta: {d['changed_components']}")
    print(f"[agent_a] Memory written: m_c42_segment = {mem_item['value'] if mem_item else 'None'}")


if __name__ == "__main__":
    run()
