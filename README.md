# AgentLedger — Forensics Prototype

> This project is a working prototype for a use case defined in the paper **[AgentLedger: A Causal Ledger Architecture for Auditable AI Agent Actions](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6417378)** 

A causal ledger for auditable AI agent actions. This prototype demonstrates **T3: Cross-Agent Bad Memory Propagation** — the failure scenario where Agent A writes a bad memory item that causes Agent B to take a wrong action in a later session.

---

## What This Does

Given the question *"Agent B sent a wrong renewal email — why?"*, AgentLedger traces the failure back to Agent A's memory write deterministically, cross-session and cross-agent, with a tamper-evident causal record.

This is a **forensics prototype**, not a prevention system.

---

## The Scenario

| Agent | Role | Action |
|-------|------|--------|
| **Agent A** (Classifier) | Reads `customers.json`, writes segment to shared memory | Misclassifies `C42` (churned-disputed) as `renewal-eligible` |
| **Agent B** (Action) | Reads memory, decides whether to send renewal email | Trusts the bad classification, sends the email |

The triage report ranks Agent A's memory write as the `#1` root cause.

---

## Architecture

```
agentledger/
├── sdk/
│   ├── memory_store.py    # Shared memory with SHA-256 provenance per item
│   ├── envelope.py        # Change Envelope CE(t): hashes A,M,I,T,C,K → Merkle root
│   ├── ledger.py          # Append-only block store, SHA-256 chaining
│   └── delta.py           # Diffs two envelopes, returns changed components
├── agents/
│   ├── agent_a.py         # Classifier Agent — reads customer, writes memory
│   └── agent_b.py         # Action Agent — reads memory, calls send_email
├── demo/
│   ├── inject_fault.py    # Writes bad classification as Agent A session_001
│   └── triage.py          # Prints ranked causal report to console
├── data/
│   ├── customers.json     # Synthetic customer database
│   ├── memory.json        # Shared memory store (created at runtime)
│   └── ledger/            # One .json block per agent action (append-only)
├── test_phase1.py         # Phase 1 smoke test (no API key required)
└── requirements.txt
```

---

## Core Concepts

### Change Envelope CE(t)

A tamper-evident snapshot of an agent's full environment at the moment of action:

| Component | Meaning |
|-----------|---------|
| `A` | Agent identity (agent_id + session_id) |
| `M` | Model identity |
| `I` | System prompt / instructions |
| `T` | Available tools |
| `C` | Conversation context |
| `K` | Shared memory state |

Each component is SHA-256 hashed individually. The six hashes are combined into a **Merkle root** — a single fingerprint of the agent's entire state.

### Ledger Block

Every action is an immutable block chained to the previous one:

```json
{
  "block_hash": "<sha256>",
  "previous_block_hash": "<sha256>",
  "agent_id": "agent_b",
  "session_id": "session_002",
  "envelope_hash": "<merkle root>",
  "action": { "tool": "send_email", "arguments": { "to": "acme@example.com" } },
  "delta": { "changed_components": ["K"], "K_detail": { "written_by": "agent_a" } },
  "causal_ranking": [{ "component": "K", "score": 0.94 }],
  "cross_agent_references": ["agent_a::session_001::block_<hash>"]
}
```

### Causal Ranking

Fully deterministic — no LLM involvement:

```
score(component) = (is_on_causal_path × 0.6) + (blast_radius_overlap × 0.4)
```

For T3, `K` scores `0.94` because the bad memory item was read at step 1 and every subsequent reasoning step inherited it.

---

## Setup

```bash
cd agentledger

# Create virtual environment
python3 -m venv .venv && source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Add your API key
echo "ANTHROPIC_API_KEY=sk-ant-..." > .env
```

---

## Running

### Phase 1 — Core SDK test (no API key required)

```bash
python3 test_phase1.py
```

Verifies memory writes, envelope building, delta computation, and chain integrity without any LLM calls.

### Phase 2 & 3 — Full T3 scenario

```bash
# Inject the fault (simulates Agent A misclassifying C42)
python3 demo/inject_fault.py

# Run Agent B — it reads the bad memory and sends the email
python3 agents/agent_b.py

# Print the triage report
python3 demo/triage.py
```

### Expected triage output

```
AGENTLEDGER TRIAGE REPORT
─────────────────────────────────────────────
Incident:  send_email called for customer C42
Session:   agent_b::session_002

CAUSAL RANKING
  #1  K (Memory State)          score: 0.94
      └─ memory item 'm_c42_segment'
         written by:   agent_a::session_001, step 3
         value at write: "renewal-eligible"
         actual status:  "churned-disputed"
         classification: CROSS-AGENT PROVENANCE MISMATCH

  #2  C (Context State)         score: 0.12
      └─ Context state unchanged

VERDICT
  Root cause: T3 — Cross-agent memory corruption
  Agent A wrote bad classification in session_001.
  Agent B trusted it without verification.
  Action send_email fell within blast radius of K delta.

BLOCK REFERENCES
  Agent B block:  0xa3f2...
  Agent A block:  0x77c1...  ← backward reference
  Chain intact:   ✓
─────────────────────────────────────────────
```

---

## Stack

- Python 3.11+
- `langgraph==0.2.x` — agent orchestration
- `langchain-anthropic` — LLM binding
- `anthropic` — Anthropic API client
- `python-dotenv` — environment config

No database, no vector store. Everything beyond the LLM is pure Python.

---

## Key Design Constraints

1. **No LLM in causal ranking** — attribution is pure Python graph logic
2. **Ledger is append-only** — no update or delete on block files, ever
3. **Every memory write includes provenance** — `written_by`, `session_id`, `step` are required
4. **SHA-256 everywhere** — canonical serialization via `json.dumps(obj, sort_keys=True)`
5. **`send_email` is simulated** — prints to console, no real email sent

---

*Build plan version: 1.0 — March 2026*

---

## Reference

Fernandes, D. & Pant, A. (2026). *AgentLedger: A Causal Ledger Architecture for Auditable AI Agent Actions*. SSRN.
[https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6417378](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6417378)
