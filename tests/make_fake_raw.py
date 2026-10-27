"""Synthetic raw files that mimic the DOCUMENTED Amazon Reviews 2023 and ModCloth schemas, to test data_scripts/ end to end.
This proves the scripts' logic, NOT that real column names match - that is what 01_inspect_schema.py on the real files is for."""
import gzip
import json
import random
from pathlib import Path

CATS = [("T-Shirt", "tshirt"), ("Polo Shirt", "polo"), ("Dress", "dress"), ("Hoodie", "hoodie"), ("Jeans", "jeans"),
        ("Sweater", "sweater")]
COLORS = ["Black", "White", "Navy", "Red", "Grey", "Beige", "Blue", "Green"]
MATS = ["Cotton", "Polyester", "Linen", "Wool", "Denim", "Fleece"]
BRANDS = ["Acme", "Northwind", "Urbanly", "Pinecrest", "Lumio", "Oakline", "Zephyr", "Kestrel", "Bramble", "Quillon"]
SENT = ["Soft and comfortable.", "Fits true to size.", "Runs small, order up.", "Runs large.", "Fabric feels cheap.",
        "Great quality, washes well.", "Colour faded after a wash.", "Looks exactly like the picture.",
        "Very durable and warm.", "A bit thin but fine for the price.", "Perfect for work.", "Too tight in the shoulders."]


def build(out: Path, n_listings=420, seed=0):
    rng = random.Random(seed)
    out.mkdir(parents=True, exist_ok=True)
    meta, revs = [], []
    for i in range(n_listings):
        cat_word, _ = rng.choice(CATS)
        color, mat, brand = rng.choice(COLORS), rng.choice(MATS), rng.choice(BRANDS)
        pid = f"P{i:05d}"
        price = round(rng.uniform(8, 90), 2)
        pr = rng.random()
        price_field = price if pr < 0.7 else (f"${price}" if pr < 0.85 else None)
        title = f"{brand} Men's {color} {mat} {cat_word} Classic Fit"
        path = ["Clothing"]
        if i % 40 == 7:
            title = f"{brand} Stainless Steel Watch Band"          # non-clothing: must be filtered out
        if i % 40 == 13:
            title, path = f"{brand} {color} Leather Dress Belt", ["Clothing, Shoes & Jewelry", "Men", "Accessories", "Belts"]
        if i % 40 == 19:
            title = f"{brand} Men's {color} Dress Socks"           # clothing word, non-garment: dropped by title
        if i % 40 == 23:                                           # kids' department, no kids word: dropped by path
            title, path = f"{brand} {color} {mat} {cat_word} Ruffle Fit", ["Clothing, Shoes & Jewelry", "Girls", "Clothing"]
        if i % 40 == 29:
            title = f"{brand} Men's {color} Cotton Pajama Pants"    # non-daywear: dropped by title
        if i % 40 == 31:
            title = f"{brand} Men's {color} Jeans Jumpsuit"         # a type we do not model: dropped
        if i % 40 == 37:
            title = f"{brand} Men's {color} Hoodie Sweater Classic"  # two of our types: dropped
        meta.append({"parent_asin": pid, "title": title, "price": price_field, "store": brand,
                     "features": [f"{mat} blend", "Machine washable"], "description": ["Great everyday item."],
                     "details": {"Brand": brand}, "average_rating": 4.2, "rating_number": 100, "categories": path,
                     "main_category": "AMAZON FASHION"})
        for k in range(rng.randint(5, 22)):
            revs.append({"parent_asin": pid, "asin": f"{pid}-v{k % 3}", "rating": rng.randint(1, 5),
                         "text": " ".join(rng.sample(SENT, 3)), "helpful_vote": rng.randint(0, 9),
                         "verified_purchase": True, "user_id": f"u{rng.randint(0, 999)}", "timestamp": 1700000000})
    with gzip.open(out / "meta_Amazon_Fashion.jsonl.gz", "wt") as f:
        f.writelines(json.dumps(m) + "\n" for m in meta)
    with gzip.open(out / "Amazon_Fashion.jsonl.gz", "wt") as f:
        f.writelines(json.dumps(r) + "\n" for r in revs)
    # ModCloth-like (JSON lines, columns as assumed in the plan) and RTR-like
    mc = []
    for item in range(30):
        label = rng.choice(["small", "fit", "large"])
        for k in range(12):
            fit = label if rng.random() < 0.75 else rng.choice(["small", "fit", "large"])
            txt = {"small": "Runs small, too tight.", "fit": "True to size, fits well.", "large": "Runs large, very loose."}[fit]
            mc.append({"item_id": item, "user_id": k, "fit": fit, "size": 8, "review_text": txt + " Nice dress.",
                       "review_summary": "ok", "category": "dresses"})
    with open(out / "modcloth_final_data.json", "w") as f:
        f.writelines(json.dumps(r) + "\n" for r in mc)
    return out


if __name__ == "__main__":
    import sys
    print(build(Path(sys.argv[1] if len(sys.argv) > 1 else "tmp_raw")))
