"""Small text helpers shared by components and data scripts. No third-party dependencies."""
from __future__ import annotations

import re

_TOK = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")

STOPWORDS = frozenset(
    "a an the and or of for to in on with is are was were be been it its this that these those i me my we you your "
    "as at by from but if so not no very really just can will would should could than then them they their".split()
)

COLOR_VOCAB = frozenset(
    "black white grey gray red blue navy green olive beige cream brown tan khaki pink purple yellow orange maroon "
    "burgundy teal turquoise gold silver charcoal ivory lavender mint coral".split()
)
MATERIAL_VOCAB = frozenset(
    "cotton polyester wool linen silk leather denim nylon spandex rayon viscose cashmere fleece velvet satin "
    "acrylic suede lace".split()
)
NEGATORS = frozenset("not no without except avoid excluding never skip dont don't".split())


def tokenize(text: str) -> list:
    return _TOK.findall((text or "").lower())


def content_tokens(text: str) -> list:
    return [t for t in tokenize(text) if t not in STOPWORDS]


def find_vocab(text: str, vocab) -> list:
    """Vocab words present in text, in order of first appearance, de-duplicated."""
    seen, out = set(), []
    for t in tokenize(text):
        if t in vocab and t not in seen:
            seen.add(t)
            out.append(t)
    return out


def parse_price(value) -> float | None:
    """Amazon `price` is float | str | None, sometimes '$12.99' or 'from $5.00'. Returns first positive number."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value) if value > 0 else None
    m = re.search(r"(\d[\d,]*\.?\d*)", str(value))
    if not m:
        return None
    try:
        v = float(m.group(1).replace(",", ""))
    except ValueError:
        return None
    return v if v > 0 else None


# canonical category -> phrases (as token lists). Longest phrase wins at each position.
CATEGORY_PHRASES = {
    "tshirt": [["t", "shirt"], ["t", "shirts"], ["tshirt"], ["tshirts"], ["tee", "shirt"], ["tee"], ["tees"]],
    "polo": [["polo", "shirt"], ["polo"], ["polos"]],
    "shirt": [["shirt"], ["shirts"], ["blouse"], ["blouses"], ["button", "down"], ["dress", "shirt"], ["dress", "shirts"]],
    # "shirt dress", "t-shirt dress" ... are dresses: the longer phrase must beat the shorter "shirt"/"t shirt" match
    "dress": [["dress"], ["dresses"], ["gown"], ["shirt", "dress"], ["shirt", "dresses"], ["t", "shirt", "dress"],
              ["tee", "dress"], ["sweater", "dress"], ["sweatshirt", "dress"], ["hoodie", "dress"], ["polo", "dress"],
              ["jumper", "dress"]],
    "jeans": [["jeans"], ["denim", "pants"]],
    "pants": [["pants"], ["trousers"], ["chinos"], ["leggings"], ["dress", "pants"], ["dress", "pant"]],
    "shorts": [["shorts"], ["dress", "shorts"]],
    "skirt": [["skirt"], ["skirts"]],
    "hoodie": [["hoodie"], ["hoodies"], ["sweatshirt"], ["sweatshirts"]],
    "sweater": [["sweater"], ["sweaters"], ["jumper"], ["cardigan"], ["pullover"]],
    "jacket": [["jacket"], ["jackets"], ["coat"], ["coats"], ["blazer"], ["dress", "jacket"], ["dress", "coat"]],
    # phrases that contain "dress" but are NOT a clothing type we model: swallowed, no category (listing is dropped)
    None: [["dress", "shoes"], ["dress", "shoe"], ["dress", "socks"], ["dress", "sock"], ["dress", "boots"],
           ["dress", "boot"], ["dress", "belt"], ["dress", "watch"], ["dress", "form"], ["dress", "code"]],
}
_CAT_FLAT = sorted(((tuple(ph), cat) for cat, phs in CATEGORY_PHRASES.items() for ph in phs),
                   key=lambda x: -len(x[0]))


def detect_categories(text: str) -> list:
    """Canonical categories mentioned in text, in order of appearance, de-duplicated. Longest phrase wins
    ('polo shirt' -> polo, not shirt; 't-shirt' -> tshirt, not shirt)."""
    toks = tokenize(text)
    out, i = [], 0
    while i < len(toks):
        for ph, cat in _CAT_FLAT:
            if tuple(toks[i:i + len(ph)]) == ph:
                if cat is not None and cat not in out:
                    out.append(cat)
                i += len(ph)
                break
        else:
            i += 1
    return out
