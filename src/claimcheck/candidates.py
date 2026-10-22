"""Candidate Retrieval (ranking). PURE PYTHON. Owner: P1.

CandidateIndex.search(query, k, allowed_ids)  -> BM25 top-k Listings (allowed_ids = constraint-filtered set when C is on)
rerank_with_taste(listings, profile)           -> stable rerank by overlap with likes / dislikes (flag M)
"""
from __future__ import annotations

from .bm25 import BM25
from .schemas import Listing, TasteProfile
from .textutil import content_tokens


def listing_text(l: Listing) -> str:
    return " ".join([l.title, l.brand, l.category, " ".join(l.colors), " ".join(l.materials),
                     " ".join(l.features[:5])])


class CandidateIndex:
    def __init__(self, listings):
        self.by_id = {l.listing_id: l for l in listings}
        ids = list(self.by_id)
        self.bm25 = BM25([listing_text(self.by_id[i]) for i in ids], ids)

    def search(self, query: str, k: int = 20, allowed_ids: set | None = None) -> list:
        hits = self.bm25.topk(query, k, allowed_ids)
        return [self.by_id[i] for i, _ in hits]


def rerank_with_taste(listings: list, profile: TasteProfile) -> list:
    likes = set(content_tokens(" ".join(profile.likes + profile.style_notes)))
    dislikes = set(content_tokens(" ".join(profile.dislikes)))
    if not likes and not dislikes:
        return list(listings)

    def score(l: Listing) -> int:
        toks = set(content_tokens(listing_text(l)))
        return len(toks & likes) - 2 * len(toks & dislikes)

    return sorted(listings, key=lambda l: -score(l))   # sorted() is stable => ties keep BM25 order
