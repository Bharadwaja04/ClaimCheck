"""Component flags + the registry of ALL ablation configurations.

One codebase, one pipeline. A configuration is nothing but a set of flags. NEVER copy the pipeline per config.
Dependencies: verify and aspects need reviews (they consume review evidence).
"""
from __future__ import annotations

from dataclasses import dataclass, asdict, replace


@dataclass(frozen=True)
class Flags:
    tools: bool = False       # T: LLM issues a search "tool call"; off => fixed BM25 top-K pool from the raw query
    constraints: bool = False  # C: deterministic Constraint Check filters the catalog BEFORE ranking
    reviews: bool = False     # R: review retrieval (RAG) evidence shown to the LLM
    verify: bool = False      # V: claim verification gate + verified-claims-only answer
    aspects: bool = False     # A: aspect-based sentiment summary per listing shown to the LLM / used by verifier
    taste: bool = False       # M: taste memory used to rerank / personalise
    occasion: bool = False    # O: clarifying question when style/occasion is vague
    tradeoff: bool = False    # X: trade-off note when >=2 candidates survive (stretch)
    retriever: str = "dense"  # "dense" | "bm25"  (review retriever)

    def validate(self) -> None:
        if self.verify and not self.reviews:
            raise ValueError("verify requires reviews")
        if self.aspects and not self.reviews:
            raise ValueError("aspects requires reviews")
        if self.retriever not in ("dense", "bm25"):
            raise ValueError("retriever must be dense|bm25")

    def short(self) -> str:
        on = [k for k, v in asdict(self).items() if v is True]
        return "+".join(on) if on else "none"


FULL = Flags(tools=True, constraints=True, reviews=True, verify=True, aspects=True, taste=True, occasion=True,
             tradeoff=True)

# name -> (flags, group, tier)
# tier 1 = needed for the 30 Oct mid-submission; tier 2 = core of the 19 Nov final; tier 3 = extra depth.
_REG: dict = {}


def _add(name: str, flags: Flags, group: str, tier: int) -> None:
    flags.validate()
    _REG[name] = (flags, group, tier)


# ---- Ladder: cumulative, one component added per step (answers "what does each addition buy?") ----
_add("L0", Flags(), "ladder", 1)                                              # plain LLM over fixed pool
_add("L1", Flags(tools=True), "ladder", 1)                                    # + tool-calling search
_add("L2", Flags(tools=True, constraints=True), "ladder", 1)                  # + deterministic constraints
_add("L3", Flags(tools=True, constraints=True, reviews=True), "ladder", 1)    # + review RAG
_add("L4", Flags(tools=True, constraints=True, reviews=True, verify=True), "ladder", 1)  # + claim verification
_add("L5", Flags(tools=True, constraints=True, reviews=True, verify=True, aspects=True), "ladder", 2)
_add("L6", Flags(tools=True, constraints=True, reviews=True, verify=True, aspects=True, taste=True), "ladder", 2)
_add("L7", Flags(tools=True, constraints=True, reviews=True, verify=True, aspects=True, taste=True, occasion=True),
     "ladder", 2)
_add("L8", FULL, "ladder", 2)                                                 # = full system

# ---- Leave-one-out from FULL (answers "what breaks if we remove X from the finished system?") ----
_add("F-C", replace(FULL, constraints=False), "leave-one-out", 2)
_add("F-R", replace(FULL, reviews=False, verify=False, aspects=False), "leave-one-out", 2)  # no review evidence at all
_add("F-V", replace(FULL, verify=False), "leave-one-out", 2)
_add("F-A", replace(FULL, aspects=False), "leave-one-out", 2)
_add("F-M", replace(FULL, taste=False), "leave-one-out", 2)
_add("F-O", replace(FULL, occasion=False), "leave-one-out", 2)
_add("F-X", replace(FULL, tradeoff=False), "leave-one-out", 2)

# ---- Solo: one component alone on top of L1 (answers "does it help without the others?") ----
_add("S-R", Flags(tools=True, reviews=True), "solo", 3)
_add("S-RV", Flags(tools=True, reviews=True, verify=True), "solo", 3)
_add("S-M", Flags(tools=True, taste=True), "solo", 3)
_add("S-O", Flags(tools=True, occasion=True), "solo", 3)

# ---- Retriever variant ----
_add("F-BM25", replace(FULL, retriever="bm25"), "retriever", 3)


def get(name: str) -> Flags:
    return _REG[name][0]


def names(tier_max: int = 3, group: str | None = None) -> list:
    return [n for n, (_, g, t) in _REG.items() if t <= tier_max and (group is None or g == group)]


def describe() -> list:
    return [{"config": n, "group": g, "tier": t, "flags": f.short(), "retriever": f.retriever}
            for n, (f, g, t) in _REG.items()]


def with_retriever(flags: Flags, retriever: str | None) -> Flags:
    return replace(flags, retriever=retriever) if retriever else flags
