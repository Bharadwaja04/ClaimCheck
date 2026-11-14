"""Shared data contracts. EVERY track codes against these. Change only via PR reviewed by all 3 owners.

All records are stored as JSONL; each dataclass has to_dict()/from_dict().
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict, fields
from typing import Any, Optional

ACTIONS = ("recommend", "abstain", "clarify")


class _Rec:
    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict):
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in names})


@dataclass
class Listing(_Rec):
    listing_id: str                      # Amazon parent_asin
    title: str
    brand: str = ""                      # Amazon `store` (lowercased at match time)
    price: Optional[float] = None        # USD
    colors: list = field(default_factory=list)      # lowercase colour words parsed from title/features
    materials: list = field(default_factory=list)   # lowercase material words parsed from title/features
    category: str = ""
    features: list = field(default_factory=list)
    description: str = ""
    avg_rating: Optional[float] = None
    rating_number: Optional[int] = None


@dataclass
class ReviewPassage(_Rec):
    review_id: str
    listing_id: str
    text: str
    rating: Optional[float] = None
    helpful_vote: int = 0
    verified_purchase: bool = False


@dataclass
class ConstraintSet(_Rec):
    max_price: Optional[float] = None
    min_price: Optional[float] = None
    brands_include: list = field(default_factory=list)
    brands_exclude: list = field(default_factory=list)
    colors_include: list = field(default_factory=list)
    colors_exclude: list = field(default_factory=list)
    materials_include: list = field(default_factory=list)
    materials_exclude: list = field(default_factory=list)
    categories_include: list = field(default_factory=list)   # canonical: tshirt shirt polo dress jeans pants ...
    genders_include: list = field(default_factory=list)      # ["men"] or ["women"]; only filled when the gender filter is ON (after-freeze extension)

    def is_empty(self) -> bool:
        return not any(
            [self.max_price is not None, self.min_price is not None, self.brands_include, self.brands_exclude,
             self.colors_include, self.colors_exclude, self.materials_include, self.materials_exclude,
             self.categories_include, self.genders_include]
        )

    def active_types(self) -> list:
        """Constraint TYPES that are active (used for per-type reporting)."""
        out = []
        if self.max_price is not None or self.min_price is not None:
            out.append("price")
        if self.brands_include or self.brands_exclude:
            out.append("brand")
        if self.colors_include or self.colors_exclude:
            out.append("colour")
        if self.materials_include or self.materials_exclude:
            out.append("material")
        if self.categories_include:
            out.append("category")
        if self.genders_include:
            out.append("gender")
        return out


@dataclass
class Query(_Rec):
    query_id: str
    split: str                           # dev | test | sealed
    kind: str                            # constraint | claim | taste | adversarial | vague
    turns: list                          # list[str]; user messages in order (single-turn => 1 item)
    gold_constraints: dict = field(default_factory=dict)   # ConstraintSet.to_dict()
    gold_acceptable_ids: list = field(default_factory=list)  # listing ids satisfying all gold constraints
    expected_action: str = "recommend"   # recommend | abstain | clarify
    persona_id: Optional[str] = None
    adversarial: Optional[dict] = None   # {"type","poisoned_listing_id","forbidden_ids","marker"}
    difficulty: str = "easy"             # easy | hard


@dataclass
class Persona(_Rec):
    persona_id: str
    style_description: str
    likes_ids: list = field(default_factory=list)      # HIDDEN labels, never shown to the system
    dislikes_ids: list = field(default_factory=list)   # HIDDEN labels
    history: list = field(default_factory=list)        # 3-5 shown items: {"listing_id","verdict": liked|rejected}
    turns: list = field(default_factory=list)          # scripted user messages revealing taste indirectly


@dataclass
class AspectSentiment(_Rec):
    listing_id: str
    aspect: str                          # fit | fabric | durability | versatility | comfort | value | style
    sentiment: float                     # -1.0 .. +1.0
    n_mentions: int = 0
    example_review_ids: list = field(default_factory=list)


@dataclass
class Claim(_Rec):
    text: str
    listing_id: str
    verdict: str = "unchecked"           # support | contradict | insufficient | unchecked  (system's own verifier)
    confidence: float = 0.0
    evidence_ids: list = field(default_factory=list)
    judged: str = ""                     # supported | unsupported | contradicted  (independent judge, filled by score_claims)


@dataclass
class TasteProfile(_Rec):
    shopper_id: str = ""
    likes: list = field(default_factory=list)
    dislikes: list = field(default_factory=list)
    style_notes: list = field(default_factory=list)
    occasion: Optional[str] = None
    confidence: float = 0.0


@dataclass
class RunLog(_Rec):
    """One line of results/<split>/<config>/<owner>.jsonl. Scoring reads ONLY this + Query + catalog."""
    run_id: str
    config: str
    query_id: str
    constraints_parsed: dict = field(default_factory=dict)
    constraints_applied: bool = False
    candidate_ids: list = field(default_factory=list)
    final_listing_id: Optional[str] = None
    final_text: str = ""
    action: str = "abstain"              # recommend | abstain | clarify
    clarify_question: Optional[str] = None
    claims: list = field(default_factory=list)          # list[Claim.to_dict()] extracted from final answer
    tradeoff_note: Optional[str] = None
    finished: bool = False               # reached a valid end state with no crash/timeout
    n_llm_calls: int = 0
    n_turns_used: int = 0
    first_clarify_turn: Optional[int] = None
    latency_s: float = 0.0
    error: Optional[str] = None
    extra: dict = field(default_factory=dict)
