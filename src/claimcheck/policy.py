"""Recommend / Abstain / Clarify policy. DETERMINISTIC, NOT an LLM call. Owner: P1.

decide_action(...) -> "recommend" | "abstain" | "clarify"
The ordering below is the contract; tests/test_policy.py pins it.
"""
from __future__ import annotations


def decide_action(*, vague_unresolved: bool, n_candidates: int, has_selection: bool,
                  verification_on: bool, claim_verdicts: list) -> str:
    if vague_unresolved:
        return "clarify"                       # not enough to go on and no more turns to learn from
    if n_candidates == 0 or not has_selection:
        return "abstain"                       # nothing satisfies the constraints / model picked nothing
    if verification_on and claim_verdicts and not any(v == "support" for v in claim_verdicts):
        return "abstain"                       # claims were made but none survived verification
    return "recommend"
