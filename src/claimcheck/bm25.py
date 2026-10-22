"""Dependency-free BM25 (Okapi). Used for candidate ranking and as the review-retrieval baseline."""
from __future__ import annotations

import math
from collections import Counter

from .textutil import content_tokens


class BM25:
    def __init__(self, docs: list, ids: list, k1: float = 1.5, b: float = 0.75):
        """docs: list[str]; ids: parallel list of ids."""
        assert len(docs) == len(ids)
        self.ids = list(ids)
        self.k1, self.b = k1, b
        self.tf = [Counter(content_tokens(d)) for d in docs]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = (sum(self.len) / len(self.len)) if self.len else 0.0
        df: Counter = Counter()
        for c in self.tf:
            df.update(c.keys())
        n = len(self.tf)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def score(self, query: str, i: int) -> float:
        s = 0.0
        tf, dl = self.tf[i], self.len[i]
        for t in set(content_tokens(query)):
            if t not in tf:
                continue
            f = tf[t]
            denom = f + self.k1 * (1 - self.b + self.b * dl / (self.avg or 1.0))
            s += self.idf.get(t, 0.0) * f * (self.k1 + 1) / denom
        return s

    def topk(self, query: str, k: int, allowed: set | None = None) -> list:
        """Returns [(id, score)] best-first. Ties broken by id for determinism."""
        scored = []
        for i, _id in enumerate(self.ids):
            if allowed is not None and _id not in allowed:
                continue
            scored.append((_id, self.score(query, i)))
        scored.sort(key=lambda x: (-x[1], str(x[0])))
        return scored[:k]
