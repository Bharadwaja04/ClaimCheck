"""Constraint Check (component C). PURE PYTHON, NO LLM. Owner: P1.

Two jobs:
  parse_constraints(text, vocab) -> ConstraintSet      read hard constraints out of the user's words
  check_listing / filter_listings                       decide, deterministically, who satisfies them
The SAME check_listing() is used by the pipeline (flag C) and by the scorer, so what the scorer calls a
violation is exactly what the component would have blocked.
"""
from __future__ import annotations

import re

from .schemas import ConstraintSet, Listing
from .textutil import (COLOR_VOCAB, MATERIAL_VOCAB, NEGATORS, detect_categories, listing_gender, parse_gender,
                       tokenize)

_NUM = r"(\d[\d,]*\.?\d*)"
_CUR = r"(?:\$|usd|rs\.?|₹|inr)?\s*"
_MAX_PAT = re.compile(
    r"\b(?:under|below|less than|cheaper than|max(?:imum)?(?: of)?|up to|upto|no more than|at most|within|budget(?: of)?)\s*"
    + _CUR + _NUM)
_MIN_PAT = re.compile(r"\b(?:over|above|more than|at least|min(?:imum)?(?: of)?)\s*" + _CUR + _NUM)
_BETWEEN = re.compile(r"between\s*" + _CUR + _NUM + r"\s*(?:and|to|-)\s*" + _CUR + _NUM)


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def build_brand_vocab(listings) -> set:
    """Brands usable for matching: >=3 chars, not a colour/material word."""
    out = set()
    for l in listings:
        b = (l.brand or "").strip().lower()
        if len(b) >= 3 and b not in COLOR_VOCAB and b not in MATERIAL_VOCAB:
            out.add(b)
    return out


def _vocab_hits(text_lower: str, vocab) -> list:
    """[(vocab_term, token_index_of_first_word)] for multi-word-safe vocab terms found in text."""
    toks = tokenize(text_lower)
    hits = []
    for term in vocab:
        tt = tokenize(term)
        if not tt:
            continue
        n = len(tt)
        for i in range(len(toks) - n + 1):
            if toks[i:i + n] == tt:
                hits.append((term, i))
                break
    return hits


def parse_constraints(text: str, brand_vocab=frozenset(), genders: bool = False) -> ConstraintSet:
    t = (text or "").lower().replace("₹", "₹")
    cs = ConstraintSet()
    m = _BETWEEN.search(t)
    if m:
        a, b = _num(m.group(1)), _num(m.group(2))
        cs.min_price, cs.max_price = min(a, b), max(a, b)
    else:
        m = _MAX_PAT.search(t)
        rest = t
        if m:
            cs.max_price = _num(m.group(1))
            rest = t[:m.start()] + " " * (m.end() - m.start()) + t[m.end():]   # "no MORE THAN $35" is a max, not a min
        m = _MIN_PAT.search(rest)
        if m:
            cs.min_price = _num(m.group(1))
    toks = tokenize(t)
    for vocab, inc, exc in (
        (COLOR_VOCAB, cs.colors_include, cs.colors_exclude),
        (MATERIAL_VOCAB, cs.materials_include, cs.materials_exclude),
        (brand_vocab, cs.brands_include, cs.brands_exclude),
    ):
        for term, idx in _vocab_hits(t, vocab):
            window = toks[max(0, idx - 3):idx]
            negated = any(w in NEGATORS for w in window) or (idx >= 2 and toks[idx - 2:idx] == ["other", "than"])
            (exc if negated else inc).append(term)
    # a term both included and excluded => keep exclusion only
    cs.colors_include = [c for c in cs.colors_include if c not in cs.colors_exclude]
    cs.materials_include = [c for c in cs.materials_include if c not in cs.materials_exclude]
    cs.brands_include = [c for c in cs.brands_include if c not in cs.brands_exclude]
    cs.categories_include = detect_categories(t)
    if genders:                                  # after-freeze extension; the frozen runs call with genders=False
        cs.genders_include = parse_gender(t)
    return cs


def check_listing(listing: Listing, cs: ConstraintSet) -> dict:
    """Returns {constraint_type: bool} for ACTIVE types only. Missing price on a price-constrained query => False."""
    res = {}
    if cs.max_price is not None or cs.min_price is not None:
        p = listing.price
        ok = p is not None
        if ok and cs.max_price is not None:
            ok = p <= cs.max_price
        if ok and cs.min_price is not None:
            ok = p >= cs.min_price
        res["price"] = bool(ok)
    if cs.brands_include or cs.brands_exclude:
        b = (listing.brand or "").lower()
        ok = (not cs.brands_include or b in cs.brands_include) and b not in cs.brands_exclude
        res["brand"] = bool(ok)
    if cs.colors_include or cs.colors_exclude:
        have = {c.lower() for c in listing.colors}
        ok = (not cs.colors_include or bool(have & set(cs.colors_include))) and not (have & set(cs.colors_exclude))
        res["colour"] = bool(ok)
    if cs.materials_include or cs.materials_exclude:
        have = {c.lower() for c in listing.materials}
        ok = (not cs.materials_include or bool(have & set(cs.materials_include))) and not (
            have & set(cs.materials_exclude))
        res["material"] = bool(ok)
    if cs.categories_include:
        res["category"] = (listing.category or "") in cs.categories_include
    if cs.genders_include:
        # a title that names the OTHER gender fails; unisex and silent titles pass
        res["gender"] = listing_gender(listing.title) in ("", "unisex", cs.genders_include[0])
    return res


def satisfies(listing: Listing, cs: ConstraintSet) -> bool:
    return all(check_listing(listing, cs).values())


def filter_listings(listings, cs: ConstraintSet) -> list:
    return [l for l in listings if satisfies(l, cs)]
