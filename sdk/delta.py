"""
delta.py — Diffs two envelopes, returns changed components and cardinality.
"""


def compute(envelope_t1: dict, envelope_t2: dict) -> dict:
    """
    Diff two Change Envelopes.

    Returns:
      {
        "changed_components": ["K", ...],
        "delta_cardinality": int,
        "model_reliability_incident": bool,  # True if |Δ| == 0
        "component_diff": { component: {"before": hash, "after": hash} }
      }
    """
    c1 = envelope_t1["components"]
    c2 = envelope_t2["components"]

    changed = []
    component_diff = {}

    for key in ("A", "M", "I", "T", "C", "K"):
        if c1.get(key) != c2.get(key):
            changed.append(key)
            component_diff[key] = {"before": c1.get(key), "after": c2.get(key)}

    cardinality = len(changed)

    return {
        "changed_components": changed,
        "delta_cardinality": cardinality,
        "model_reliability_incident": cardinality == 0,
        "component_diff": component_diff,
    }
