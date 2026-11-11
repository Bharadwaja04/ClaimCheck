"""Trade-off Explanation (flag X, stretch). Owner: P3.

explain_tradeoff(llm, a, b, aspects_a, aspects_b) -> str
Only states differences that come from VERIFIED data (catalog price/rating/review counts and aspect sentiment).
v1 (2026-11-05): written by code, no model call. On real dev data the model got the comparison backwards ("gains a higher
rating" at 3.8 against 4.2, "gains ... a higher rating, but gives up ... a higher rating") in many of 20 notes.
"""
from __future__ import annotations

from .llm import LLMClient
from .schemas import Listing

MIN_RATING_GAP = 0.1
MIN_COUNT_RATIO = 2
# two samples of 15 reviews of the SAME product differ by 0.31 on average, and by 1.0 or more on 8% of aspects (5 Nov dev
# check), so only a gap above that noise is worth telling the shopper
MIN_ASPECT_MENTIONS = 3
MIN_ASPECT_GAP = 1.0
MAX_ASPECTS = 2


def _differences(a: Listing, b: Listing, aspects_a, aspects_b) -> list:
    out = []
    if a.price is not None and b.price is not None and abs(a.price - b.price) >= 0.01:
        word = "more" if a.price > b.price else "less"
        out.append(f"costs ${abs(a.price - b.price):.2f} {word} (${a.price:.2f} vs ${b.price:.2f})")
    if a.avg_rating is not None and b.avg_rating is not None and abs(a.avg_rating - b.avg_rating) >= MIN_RATING_GAP:
        word = "higher" if a.avg_rating > b.avg_rating else "lower"
        out.append(f"is rated {word} ({a.avg_rating} vs {b.avg_rating})")
    if a.rating_number and b.rating_number:
        if a.rating_number >= MIN_COUNT_RATIO * b.rating_number:
            out.append(f"has more ratings ({a.rating_number} vs {b.rating_number})")
        elif b.rating_number >= MIN_COUNT_RATIO * a.rating_number:
            out.append(f"has fewer ratings ({a.rating_number} vs {b.rating_number})")
    theirs = {x.aspect: x for x in aspects_b or []}
    gaps = []
    for x in aspects_a or []:
        y = theirs.get(x.aspect)
        if y and min(x.n_mentions, y.n_mentions) >= MIN_ASPECT_MENTIONS and abs(x.sentiment - y.sentiment) >= MIN_ASPECT_GAP:
            gaps.append((abs(x.sentiment - y.sentiment), x.aspect, "better" if x.sentiment > y.sentiment else "worse"))
    for _, aspect, word in sorted(gaps, key=lambda g: -g[0])[:MAX_ASPECTS]:
        out.append(f"has {word} reviews on {aspect}")
    return out


def explain_tradeoff(llm: LLMClient, a: Listing, b: Listing, aspects_a=None, aspects_b=None) -> str | None:
    diffs = _differences(a, b, aspects_a, aspects_b)
    if not diffs:
        return None
    joined = diffs[0] if len(diffs) == 1 else ", ".join(diffs[:-1]) + " and " + diffs[-1]
    return f"Compared with {' '.join(b.title.split()[:6])}, this one {joined}."
