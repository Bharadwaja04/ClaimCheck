"""STEP 6: simulated shoppers with HIDDEN taste labels.   (OWNER: P2)

    python data_scripts/06_make_personas.py --data data/processed --n 30

Method follows the persona-construction idea of Shopping Companion Bench (our own rules/data, not their data):
a persona = a style archetype + a category + hidden like/dislike listing sets computed by rule from the catalog.
The shopper's first message is vague about taste; the second message reveals taste INDIRECTLY (never says "I like
listing X"). Hidden labels live in personas.jsonl and are used ONLY by metrics.taste_accuracy.
Archetype rules are deliberately simple; P2 should eyeball 5 personas per archetype and tighten the rules.
Tightened after the 26 Oct hand check (docs/HANDCHECK.md): 12 of 20 like-lists were bad; minimal-dark was dropped.
Round 3 (27 Oct): cozy-neutral 4 of 5 bad, so its like words and categories were narrowed. Round 4: robes, lab coats,
uniforms and scrubs get no label; novelty-animal words count against cozy-neutral.
"""
import argparse
import random
import re
from collections import Counter, defaultdict

from common import sys  # noqa: F401
from claimcheck.data_io import load_catalog, read_jsonl, write_jsonl
from claimcheck.schemas import Persona, Query
from claimcheck.textutil import tokenize

CAT_WORD = {"tshirt": "t-shirt", "polo": "polo shirt", "shirt": "shirt", "dress": "dress", "jeans": "jeans",
            "pants": "pants", "shorts": "shorts", "skirt": "skirt", "hoodie": "hoodie", "sweater": "sweater",
            "jacket": "jacket"}
# "minimal-dark" (work; dark, no logos or prints) was dropped after the hand check: likes need a dark colour, colour is known
# for only 14% of listings, and what was left were mostly band / slogan tees, costumes and formal wear (5 of 5 bad).
ARCH = {
    "bold-bright": dict(like_colors={"red", "yellow", "orange", "pink", "purple", "teal"},
                        like_words={"print", "printed", "graphic", "floral", "pattern"},
                        dislike_words={"work", "office", "business", "suit", "suits", "uniform"},
                        dislike_colors={"black", "grey", "gray", "charcoal", "beige"},
                        occasion="a party", reveal="I want something that stands out, bright colours and fun prints"),
    # "soft" is in almost every product text (club dresses, slogan tees matched it), so only clearly cozy words count;
    # summer types are skipped: their few likes came from the colour alone (white tour tees, beach dresses)
    "cozy-neutral": dict(like_colors={"beige", "cream", "brown", "tan", "white", "ivory"},
                         like_words={"cozy", "fleece", "sherpa", "fuzzy", "fluffy", "plush", "waffle", "flannel", "cashmere"},
                         dislike_words={"graphic", "print", "logo", "neon", "sequin", "sequins", "party", "prom", "rhinestone",
                                        "rhinestones", "pearl", "pearls", "beaded", "ruffle", "ruffles", "lolita", "formal",
                                        "gown", "gowns", "bridesmaid", "bride", "wedding", "evening", "tutu", "tulle", "sexy",
                                        "club", "bodycon", "cutout", "funny", "novelty", "floral", "leather", "anime", "cartoon",
                                        "3d", "metallic", "shiny", "glitter", "bunny", "rabbit", "ear", "ears", "tail", "animal",
                                        "unicorn", "dinosaur", "cat", "bear"},
                         dislike_colors={"red", "orange", "purple"},
                         skip_cats={"shorts", "skirt", "tshirt", "dress", "polo", "jeans"},
                         occasion="everyday", reveal="I like soft, warm, neutral tones, nothing flashy"),
    # "stretch" / "quick" matched ruffle tops, maternity dresses and leopard maxis, so only clear gym words count
    "sporty": dict(like_colors=set(), like_words={"sport", "sports", "performance", "athletic", "moisture", "wicking", "workout",
                                                  "gym", "running", "training", "compression", "yoga", "jogger", "joggers"},
                   dislike_words={"floral", "lace", "satin", "velvet", "ruffle", "ruffled", "maxi", "christmas", "ugly",
                                  "tweed", "blazer"},
                   dislike_colors=set(), occasion="the gym", skip_cats={"dress", "sweater", "jeans"},
                   reveal="I need something that moves with me, athletic and breathable"),
}
# Kids' items, sleepwear, swimwear, underwear, costumes and workwear (robes, lab coats, uniforms, scrubs; round 4) were liked by
# adult shoppers; so were items filed under the wrong type ("Dress Pants" -> dress, "Jeans Jacket" -> jeans, belts). No label.
NO_LABEL = re.compile(r"\b(baby|babies|toddlers?|kids?|girls?|boys?|youth|infants?|newborns?|juniors?|pajamas?|pyjamas?|pjs|"
                      r"nightgowns?|nightshirts?|sleepwear|lounge|robes?|bathrobes?|swim\w*|bikinis?|tankinis?|trunks|panties|"
                      r"underwear|underpants|shapewear|lingerie|costumes?|cosplay|halloween|maternity|belts?|lab coats?|"
                      r"uniforms?|scrubs|dress (pants|trousers|shirts?)|jeans? (jackets?|leggings|shorts|overalls))\b", re.I)


def labels(arch, group):
    likes, dis = [], []
    for l in group:
        toks = set(tokenize(" ".join([l.title] + l.features[:3])))
        c = {x.lower() for x in l.colors}
        like = bool(c & arch["like_colors"]) or bool(toks & arch["like_words"])
        bad = bool(c & arch["dislike_colors"]) or bool(toks & arch["dislike_words"])
        if like and not bad:
            likes.append(l.listing_id)
        elif bad and not like:
            dis.append(l.listing_id)
    return likes, dis


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/processed")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--seed", type=int, default=2)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    ls = load_catalog(a.data).all_listings()
    by_cat = defaultdict(list)
    for l in ls:
        if l.category in CAT_WORD and not NO_LABEL.search(l.title):
            by_cat[l.category].append(l)
    cats = [c for c, v in by_cat.items() if len(v) >= 15]
    personas, queries = [], []
    # every FEASIBLE (archetype, category) combination, then round-robin over them (an infeasible archetype must
    # never stall the loop). More categories in the catalog => more diverse personas.
    combos = []
    for name, arch in ARCH.items():
        for c in cats:
            if c in arch.get("skip_cats", ()):
                continue
            likes, dis = labels(arch, by_cat[c])
            if len(likes) >= 3 and len(dis) >= 2:
                combos.append((name, c, likes, dis))
    if not combos:
        raise SystemExit("no feasible (archetype, category) pair: widen the catalog or loosen ARCH rules")
    print(f"{len(combos)} feasible (archetype, category) combos; archetypes covered: {sorted({c[0] for c in combos})}")
    rng.shuffle(combos)
    for i in range(a.n):
        name, c, likes, dis = combos[i % len(combos)]
        arch = ARCH[name]
        pid = f"p{i + 1:03d}"
        turns = [f"I need a new {CAT_WORD[c]} for {arch['occasion']}", arch["reveal"]]
        hist = ([{"listing_id": x, "verdict": "liked"} for x in rng.sample(likes, min(2, len(likes)))] +
                [{"listing_id": x, "verdict": "rejected"} for x in rng.sample(dis, min(2, len(dis)))])
        personas.append(Persona(persona_id=pid, style_description=f"{name} / {c}", likes_ids=likes, dislikes_ids=dis,
                                history=hist, turns=turns))
        queries.append(Query(query_id=f"p{i + 1:03d}", split="", kind="taste", turns=turns,
                             gold_constraints={}, gold_acceptable_ids=[], expected_action="recommend",
                             persona_id=pid, difficulty="hard"))
    for i, q in enumerate(queries):                            # ~25% dev, ~10% sealed, rest test
        q.split = "dev" if i % 4 == 0 else ("sealed" if i % 10 == 9 else "test")
    write_jsonl(f"{a.data}/personas.jsonl", [p.to_dict() for p in personas])
    keep = [r for r in read_jsonl(f"{a.data}/queries.jsonl") if r["kind"] != "taste"]
    write_jsonl(f"{a.data}/queries.jsonl", keep + [q.to_dict() for q in queries])
    print(f"{len(personas)} personas;", Counter(p.style_description.split(" / ")[0] for p in personas),
          Counter(q.split for q in queries))
    if len(combos) < a.n:
        print(f"NOTE: only {len(combos)} distinct (archetype, category) combos for {a.n} personas - some share hidden "
              "labels. Fine for a first pass; add categories/archetypes to diversify.")


if __name__ == "__main__":
    main()
