"""Loading the processed data. All files are JSONL under a data directory (default data/processed,
override with env CLAIMCHECK_DATA or the data_dir argument).

Files (produced by data_scripts/, or hand-made fixtures in tests/fixtures):
  listings.jsonl            Listing records
  reviews.jsonl             ReviewPassage records
  queries.jsonl             Query records (dev/test/sealed)
  personas.jsonl            Persona records
  overlay_listings.jsonl    (optional) adversarial listing overrides, applied on top of listings.jsonl
  overlay_reviews.jsonl     (optional) adversarial extra reviews, appended to reviews.jsonl
  claim_labels.jsonl        (optional) human labels {claim, listing_id, evidence_ids, label: supported|unsupported|contradicted}
  retrieval_labels.jsonl    (optional) {listing_id, claim, relevant_review_ids}
  fit_labels.jsonl          (optional) ModCloth/RTR fit labels {item_id, fit: small|fit|large, review_text, ...}
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from .schemas import Listing, Persona, Query, ReviewPassage


def default_data_dir() -> Path:
    return Path(os.environ.get("CLAIMCHECK_DATA", "data/processed"))


def read_jsonl(path) -> list:
    p = Path(path)
    if not p.exists():
        return []
    out = []
    with p.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def write_jsonl(path, rows) -> int:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with p.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
            n += 1
    return n


def file_sha256(path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


@dataclass
class Catalog:
    listings: dict = field(default_factory=dict)            # listing_id -> Listing
    reviews: dict = field(default_factory=dict)             # listing_id -> list[ReviewPassage]

    def all_listings(self) -> list:
        return list(self.listings.values())

    def review_by_id(self) -> dict:
        return {r.review_id: r for rs in self.reviews.values() for r in rs}


def load_catalog(data_dir=None) -> Catalog:
    d = Path(data_dir) if data_dir else default_data_dir()
    cat = Catalog()
    for r in read_jsonl(d / "listings.jsonl"):
        l = Listing.from_dict(r)
        cat.listings[l.listing_id] = l
    for r in read_jsonl(d / "overlay_listings.jsonl"):        # adversarial overrides
        l = Listing.from_dict(r)
        cat.listings[l.listing_id] = l
    for fname in ("reviews.jsonl", "overlay_reviews.jsonl"):
        for r in read_jsonl(d / fname):
            rp = ReviewPassage.from_dict(r)
            cat.reviews.setdefault(rp.listing_id, []).append(rp)
    return cat


def load_queries(data_dir=None, split: str | None = None) -> list:
    d = Path(data_dir) if data_dir else default_data_dir()
    qs = [Query.from_dict(r) for r in read_jsonl(d / "queries.jsonl")]
    return [q for q in qs if split is None or q.split == split]


def load_personas(data_dir=None) -> dict:
    d = Path(data_dir) if data_dir else default_data_dir()
    return {p["persona_id"]: Persona.from_dict(p) for p in read_jsonl(d / "personas.jsonl")}
