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


# ---- kids' items: excluded from the catalog (decision 2026-10-26: "red dress under $50" must not be answered with a girls' dress)
_KID_STRONG = re.compile(r"\b(toddlers?|infants?|newborns?|baby|babies|kids?|children|childrens)\b", re.I)
_KID_WEAK = re.compile(r"\b(boys?|girls?|youth)\b", re.I)
_KID_ADULT = re.compile(r"\b(women|womens|woman|men|mens|ladies|lady|adults?)\b", re.I)
# adult items that contain a kid-looking word
_KID_EXEMPT = re.compile(r"\bbaby\s*(blue|pink|yellow|powder|doll)\b|\bbabydoll\b|\bboy\s*(short|shorts|leg|friend)s?\b|"
                         r"\bboyfriend\b|\bbig\s+boy\b|\bgirl\s*(power|friend)\b", re.I)
KID_DEPARTMENTS = frozenset({"boys", "girls", "baby"})   # Amazon categories[1] (department), when available


def is_kids_item(title: str, department: str = "") -> bool:
    """True if the listing is clothing for children. Strong words (baby, toddler, kids, infant ...) always count;
    weak words (boys, girls, youth) count only when the title names no adult ('Women', 'Men', 'Ladies', 'Adult').
    'Juniors' is a women's size range, so it is NOT a kids word. 'Baby blue', 'boyfriend', 'boy shorts' are adult."""
    if (department or "").strip().lower() in KID_DEPARTMENTS:
        return True
    t = _KID_EXEMPT.sub(" ", title or "")
    if _KID_STRONG.search(t):
        return True
    return bool(_KID_WEAK.search(t)) and not _KID_ADULT.search(t)


# ---- gender (AFTER-FREEZE EXTENSION, off by default; the frozen runs never use it) ----
_G_WOMEN_TITLE = re.compile(r"\b(women|womens|woman|womans|ladies|lady|female|juniors?)\b", re.I)
_G_MEN_TITLE = re.compile(r"\b(men|mens|man|mans|male|gentlemen)\b", re.I)
_G_UNISEX_TITLE = re.compile(r"\bunisex\b", re.I)
_G_WOMEN_ASK = frozenset("women womens woman womans ladies lady female her wife girlfriend mom mother sister".split())
_G_MEN_ASK = frozenset("men mens man mans male guys gentleman gentlemen him husband boyfriend dad father brother".split())


def listing_gender(title: str) -> str:
    """'men' | 'women' | 'unisex' | '' (title says nothing). Both genders named, or 'unisex', counts as unisex."""
    t = title or ""
    w, m, u = bool(_G_WOMEN_TITLE.search(t)), bool(_G_MEN_TITLE.search(t)), bool(_G_UNISEX_TITLE.search(t))
    if u or (w and m):
        return "unisex"
    return "women" if w else "men" if m else ""


def parse_gender(text: str) -> list:
    """['men'] or ['women'] when the shopper names exactly one gender (men, women, for him, for my dad, ...);
    [] when none is named, both are named, or the word is negated ('not for men')."""
    toks = tokenize(text)
    found = set()
    for i, w in enumerate(toks):
        g = "women" if w in _G_WOMEN_ASK else "men" if w in _G_MEN_ASK else None
        if g is None:
            continue
        if any(x in NEGATORS for x in toks[max(0, i - 3):i]):
            return []
        found.add(g)
    return sorted(found) if len(found) == 1 else []
