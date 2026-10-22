"""Trade-off Explanation (flag X, stretch). Owner: P3.

explain_tradeoff(llm, a, b, aspects_a, aspects_b) -> str
Only states differences that come from VERIFIED data (catalog price/rating/review counts and aspect sentiment).
"""
from __future__ import annotations

from .aspects import aspect_summary
from .llm import LLMClient
from .schemas import Listing

PROMPT = """[[TASK:tradeoff]]
Two products both meet the shopper's constraints. In at most 2 sentences, explain what the shopper gains and gives up
by choosing A over B. Use ONLY the facts below; do not invent anything.

A: {a_title} | price {a_price} | rating {a_rating} from {a_n} reviews | aspects: {a_asp}
B: {b_title} | price {b_price} | rating {b_rating} from {b_n} reviews | aspects: {b_asp}

Reply with ONLY JSON: {{"note":"..."}}"""


def explain_tradeoff(llm: LLMClient, a: Listing, b: Listing, aspects_a=None, aspects_b=None) -> str | None:
    data = llm.generate_json(PROMPT.format(
        a_title=a.title, a_price=a.price, a_rating=a.avg_rating, a_n=a.rating_number,
        a_asp=aspect_summary(aspects_a or []),
        b_title=b.title, b_price=b.price, b_rating=b.avg_rating, b_n=b.rating_number,
        b_asp=aspect_summary(aspects_b or [])))
    note = data.get("note") if isinstance(data, dict) else None
    return note.strip() if isinstance(note, str) and note.strip() else None
