"""Review Retrieval (RAG, flag R). Owner: P3.

Per-listing retrieval: given a listing and a claim, return the k review passages most relevant to the claim.
Per-listing indices are tiny (<=200 reviews), so dense retrieval is plain numpy cosine - NO FAISS needed.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from .bm25 import BM25
from .data_io import Catalog
from .schemas import ReviewPassage

MAX_PASSAGE_CHARS = 700


class ReviewRetriever(ABC):
    @abstractmethod
    def retrieve(self, listing_id: str, claim: str, k: int = 5) -> list: ...


class BM25ReviewRetriever(ReviewRetriever):
    def __init__(self, catalog: Catalog):
        self.cat = catalog
        self._idx: dict = {}

    def _index(self, listing_id: str):
        if listing_id not in self._idx:
            rs = self.cat.reviews.get(listing_id, [])
            self._idx[listing_id] = (rs, BM25([r.text for r in rs], [r.review_id for r in rs]) if rs else None)
        return self._idx[listing_id]

    def retrieve(self, listing_id: str, claim: str, k: int = 5) -> list:
        rs, bm = self._index(listing_id)
        if not rs:
            return []
        by_id = {r.review_id: r for r in rs}
        return [by_id[i] for i, s in bm.topk(claim, k) if s > 0]


class DenseReviewRetriever(ReviewRetriever):
    """sentence-transformers + numpy cosine. Model is small enough to share the GPU with the LLM (or run on CPU)."""

    def __init__(self, catalog: Catalog, model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
                 device: str = "cpu"):
        from sentence_transformers import SentenceTransformer  # lazy
        self.cat = catalog
        self.model = SentenceTransformer(model_name, device=device)
        self._emb: dict = {}

    def retrieve(self, listing_id: str, claim: str, k: int = 5) -> list:
        import numpy as np
        rs = self.cat.reviews.get(listing_id, [])
        if not rs:
            return []
        if listing_id not in self._emb:
            self._emb[listing_id] = self.model.encode([r.text[:MAX_PASSAGE_CHARS] for r in rs],
                                                      normalize_embeddings=True)
        q = self.model.encode([claim], normalize_embeddings=True)[0]
        sims = self._emb[listing_id] @ q
        order = np.argsort(-sims)[:k]
        return [rs[i] for i in order]


def make_retriever(kind: str, catalog: Catalog) -> ReviewRetriever:
    if kind == "bm25":
        return BM25ReviewRetriever(catalog)
    if kind == "dense":
        return DenseReviewRetriever(catalog)
    raise ValueError(kind)
