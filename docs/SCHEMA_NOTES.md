# Schema notes (P2, task 1)

Inspected 2026-10-23/24 by Charan (P2) with `data_scripts/01_inspect_schema.py` (first 20,000 records per file unless noted).

## Files

| File | Source | Size |
|---|---|---|
| `meta_Amazon_Fashion.jsonl.gz` | https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw/meta_categories/meta_Amazon_Fashion.jsonl.gz | 224 MB |
| `Amazon_Fashion.jsonl.gz` | https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw/review_categories/Amazon_Fashion.jsonl.gz | 292 MB |
| `modcloth_final_data.json` | https://www.kaggle.com/datasets/rmisra/clothing-fit-dataset-for-size-recommendation | 41 MB |
| `renttherunway_final_data.json` | same Kaggle dataset | 123 MB |

The UCSD URLs in `PLAN.md` §4.1 and `02_build_catalog.py` are correct (no longer UNVERIFIED). Both fit files are JSON-lines.

## Sanity checks (TASKS/P2 task 1)

| Check | Expected | Found | OK? |
|---|---|---|---|
| meta fields | `parent_asin, title, price, store, features` | all present; `store` 96.9%, `features` 56.0%, `price` 10.5% | yes |
| review fields | `parent_asin, text, helpful_vote` | all present at 100% (also `rating`, `verified_purchase`) | yes |
| fit files: `fit` column | values small / fit / large | exactly those three values in both files (counts below) | yes |
| fit files: other names in `FIELD_ALIASES` (03) | `item_id, review_text, review_summary, size, category` | all present under those exact names | yes |
| **parseable price** | ≥ ~15% of meta rows | **10.5% (first 20k), 8.2% (first 200k)** | **no** |

No field names differ from `PLAN.md` §4.2, so no alias changes are needed in `02` or `03`.

Other notes:
- meta `categories` and `bought_together` are empty (0%); `description` is only 9.1%. `02` does not depend on any of them.
- ModCloth `review_text` is only 66.4% filled, so a third of ModCloth fit labels have no text to verify against. RTR text is 100%.
- `fit` value counts (whole files): ModCloth fit 56,757 · large 13,059 · small 12,974; RTR fit 142,058 · large 24,707 · small 25,779.

## Price coverage problem: Amazon_Fashion is too small

Because price was below 15%, I ran `02_build_catalog.py` on the full `Amazon_Fashion` files once (output thrown away, not in
`data/processed/`) to see what the low price coverage means for the catalog:

| Setting | pass 1 (title + price + category) | Listings with enough reviews | Categories with ≥ 100 listings |
|---|---|---|---|
| default `--min-reviews 10` | 10,757 | **920** | 4 (dress 198, shirt 139, tshirt 138, pants 113) |
| `--min-reviews 5` | 10,757 | **1,650** | 7 |

Task 2 needs 3,000–5,000 listings and ≥ 5 categories with ≥ 100 listings each. `Amazon_Fashion` misses that even with the
minimum review count relaxed below the `PLAN.md` §15.2 fallback of 6.

**Decision (2026-10-24, agreed with the lead, `PLAN.md` §15.2):** switch to `Clothing_Shoes_and_Jewelry`. See the next section.

## Clothing_Shoes_and_Jewelry (the category we now use)

| File | Source | Size |
|---|---|---|
| `meta_Clothing_Shoes_and_Jewelry.jsonl.gz` | https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw/meta_categories/meta_Clothing_Shoes_and_Jewelry.jsonl.gz | 4.1 GB |
| `Clothing_Shoes_and_Jewelry.jsonl.gz` | https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw/review_categories/Clothing_Shoes_and_Jewelry.jsonl.gz | 7.1 GB |

**Schema:** same fields as `Amazon_Fashion`, so no script changes are needed. Parseable price is **54.2%** (vs 8.2%). `features` is 94.9%
filled (vs 56.0%), and `categories` (Amazon's own category path) is 100% filled here (it was empty in `Amazon_Fashion`).

**Catalog build** (`02_build_catalog.py`, default settings):

| | Value | Task 2 target | OK? |
|---|---|---|---|
| pass 1: title + price + category | 513,988 | | |
| pass 2: ≥ 10 usable reviews | 116,012 | | |
| listings written (seeded sample, `--max-listings 4000`) | 4,000 | 3,000–5,000 | yes |
| reviews written | 169,810 | | |
| reviews per listing | min 10 · median 28 · mean 42.5 · max 100 | median ~15+ | yes |
| categories with ≥ 100 listings | 9 of 11 (jeans 89, polo 70 below) | ≥ 5 | yes |
| price | min $0.01 · median $25.99 · 90th pct $50.99 · max $600 | | |
| brand present | 99.8% (2,626 brands) | | |
| material found | 90.8% | | |
| colour found | **16.2%** | | see below |

Category mix: dress 821 · shirt 704 · tshirt 602 · pants 396 · jacket 379 · sweater 326 · shorts 253 · hoodie 232 · skirt 128 · jeans 89 · polo 70.

**Trial runs of `04` and `06`** (on a throwaway copy, not committed): 90 easy, 70 hard, 30 unsatisfiable, 20 vague queries;
parser recall 1.000 / 0.959 / 1.000; 30 personas over 4 archetypes. So the catalog is big enough for every query kind.

### Issues found (to fix before the freeze)

1. **Non-garments get a clothing category from a word in the title** (`detect_categories` takes the first category word).
   "Dress shoes", "dress socks", "dress watch", "dress belt", "uniform dress tie clip" become `dress`; "Polo Ralph Lauren … socks" becomes
   `polo`; "T-Shirt Bra" becomes `tshirt`. A rough title-word scan flags about 350 of 4,000 listings (≈ 9%; 229 of them in `dress`).
   Effect on the trial queries: 9 of 70 hard queries have a non-garment among their 1–3 correct answers, and 4 have *only* non-garments
   as correct answers. Personas are affected too.
2. **Colour is found for only 16.2% of listings.** On Amazon, colour is usually a per-variant option, not part of the parent title.
   Queries are generated only from colour-tagged listings, so scoring stays consistent (`PLAN.md` §4.3.3). But a listing whose title
   doesn't name its colour can never be a correct answer to a colour query. That's a limitation to state in the report.
3. One $0.01 listing (an anklet, filed as `dress`). `04` skips a category for unsatisfiable queries when its cheapest item is under $3.

**Fix for 1 (applied 2026-10-25, OK from the lead):** `build_listing` in `02` now drops a listing when its Amazon `categories` path
(levels 2–4) mentions Shoes, Watches, Jewelry, Accessories, Handbags, Luggage or Wallets, or when its title has socks / stays / bra /
watch / bracelet / shoes / sandals / sneakers (`is_non_garment`). This also drops costumes (path "Costumes & Accessories") and the
$0.01 anklet. Covered by `tests/test_data_scripts.py` (a fake "Dress Belt" under an Accessories path and fake "Dress Socks").

Catalog rebuilt with the filter (same command, seed 0):

| | Before filter | After filter |
|---|---|---|
| pass 1 / pass 2 | 513,988 / 116,012 | 476,146 / 104,467 |
| listings / reviews | 4,000 / 169,810 | 4,000 / 165,744 |
| reviews per listing (median) | 28 | 26 |
| categories with ≥ 100 listings | 9 | 9 (jeans 74, polo 79 below) |
| titles with an accessory word (rough scan) | 354 (8.8%) | 65 (1.6%), mostly real garments ("dress with belt", "cap sleeves") |
| colour found | 16.2% | 14.4% (many "gold"/"silver" items were jewelry) |

Category mix after: shirt 696 · tshirt 692 · dress 624 · pants 488 · jacket 366 · sweater 312 · shorts 284 · hoodie 238 · skirt 147 ·
polo 79 · jeans 74. Known leftovers: about 6 belts and 1 pair of boots that sit outside an Accessories/Shoes path (≈ 0.2%). These are left in
on purpose: a "belt" word rule would also drop belted dresses and shorts. The query hand check will catch them if they become a gold answer.
Two listings are under $3 (leggings $2.00, a shirt $0.67), so `04` will not build unsatisfiable queries for `pants` or `shirt`.

**Rebuilt 2026-10-26 after the lead's category fix** (`textutil.py`: "dress shirt/pants" → shirt/pants, "shirt dress" → dress,
"dress shoes/socks/belt" → no category; DECISIONS.md). Same command, seed 0: pass 1 / pass 2 = 475,860 / 104,380; 4,000 listings,
167,885 reviews; median 26 reviews per listing; colour found 14.6%. The seeded sample of 4,000 is drawn from the eligible pool, and the
pool changed slightly, so the draw changed: only 168 listings are in both versions (2 of them changed category). Category mix: shirt 697 ·
tshirt 669 · dress 604 · pants 488 · jacket 401 · sweater 300 · shorts 269 · hoodie 269 · skirt 149 · jeans 78 · polo 76. Under $3:
a $1.58 shirt and $2.99 shorts. `03` (fit files) does not read the catalog, so it was not rerun.

**Rebuilt 2026-10-27: adults' everyday clothes only** (root-cause check in `docs/HANDCHECK.md`, round 6). In that catalog 14% of
listings were kids' items (Amazon department Girls 229 / Baby 132 / Boys 119, plus kids' words in titles) and 8% sleepwear,
swimwear, underwear, costumes, workwear or maternity wear; they were the only correct answers to 15 hard questions. `02` now drops
kids' items (`textutil.is_kids_item` on the title plus the Amazon department, `categories[1]`) and non-daywear by title words
(`NON_DAYWEAR_TITLE`; "halloween" on its own is kept, it also names ordinary Halloween-print clothes). Pass 1 drops: kids 62,654,
non-garment 31,416, non-daywear 28,420; 384,786 listings left, 81,462 with ≥ 10 reviews. 4,000 listings, 174,277 reviews, median 28
reviews per listing, colour found 13.8%. Category mix: shirt 780 · tshirt 700 · dress 535 · jacket 450 · pants 445 · sweater 318 ·
hoodie 244 · shorts 218 · skirt 138 · polo 91 · jeans 81. Under $3: three t-shirts ($1.99–$2.99).

The sample of 4,000 is now **stable**: the listings with the lowest `sha256(seed:parent_asin)` are kept, so a later filter change
only replaces the listings it removes. Checked: adding scrub tops, chef coats, safety wear, sleep pants, boxer briefs and nursing
tops to the filter replaced 31 listings and kept the other 3,969 (with the old random shuffle only 168 of 4,000 survived a change).

Trial run on the filtered catalog (throwaway copy): `04` → 90 easy / 70 hard / 30 unsat / 20 vague (parser recall 1.000 / 0.986 / 1.000),
`05` → 27 adversarial (9 per type), `06` → 30 personas over 4 archetypes. So every generator runs on this catalog.

## Fit labels (`03`, run 2026-10-25)

`modcloth: kept 82,790` · `rtr: kept 192,544` → 275,334 fit-labelled reviews and **3,012 claim-eval rows** (target ≥ 200).
- `gold`: 2,656 support / 356 contradict. Claims: "fits true to size" 2,300 · "runs small" 356 · "runs large" 356. A verifier that always
  says "support" would score 88%, so `fit_verifier_eval` should be read per class, not as one accuracy.
- Sources: 183 ModCloth rows, 2,829 RTR rows. Rows are sorted by item id, so the default `--limit 200` is almost all ModCloth.
- Reviews per row: 8–1,586 (median 20). The eval only reads the BM25 top-5, so long rows are fine.
- Sizes: `fit_labels.jsonl` 115 MB, `fit_claim_eval.jsonl` 47 MB. Both are too big for git (GitHub's limit is 100 MB, and
  CONTRIBUTING.md says ~20 MB), so they are git-ignored and go into the Kaggle Dataset with listings/reviews.

**Eyeball check of 20 random listings** (seeded sample, `data/raw/catalog_sample_50_checked.csv`, rows 1–20, checked by hand
on 2026-10-25): **16 of 20 correct, 4 wrong (20%)**.

| Row | Parsed as | Actually | Caught by the proposed filter? |
|---|---|---|---|
| 1 | jeans | a pack of belts (path: Men > Accessories > Belts) | yes |
| 7 | jacket | a chef coat (path: Women > Uniforms, Work & Safety) | no. Borderline: it *is* a work jacket |
| 13 | dress | fairy wings costume accessory (path: Costumes & Accessories) | yes |
| 18 | dress | girls' dress shoes (path: Girls > Shoes) | yes |

Rows 21–50 were not marked by hand, but row 34 (kitten-heel pumps parsed as `dress`, path: Women > Shoes) is the same problem, and
the filter catches it. Uniforms are not filtered on purpose: the 71 listings under "Uniforms, Work & Safety" are mostly real garments
(bomber jackets, scrubs, lab coats, work shirts). Each listing gets exactly one category, so a set (row 19, blazer + pants suit)
counts only as `jacket`. Colour comes from the title words, so it is right when the title names the item's colour (row 4: "Black
Short Sleeve … Top").

## Raw output

### meta_Amazon_Fashion.jsonl.gz

```
data/raw/meta_Amazon_Fashion.jsonl.gz: 20000 records read

field                        non-null %  types / example
main_category                    100.0%  {'str': 20000}  e.g. 'AMAZON FASHION'
title                            100.0%  {'str': 20000}  e.g. "YUEDGE 5 Pairs Men's Moisture Control Cushioned Dry Fit Casual Athletic Crew Soc"
average_rating                   100.0%  {'float': 20000}  e.g. '4.6'
rating_number                    100.0%  {'int': 20000}  e.g. '16'
images                           100.0%  {'list': 20000}  e.g. "[{'thumb': 'https://m.media-amazon.com/images/I/41+cCfaVOFS._AC_SR38,50_.jpg', '"
parent_asin                      100.0%  {'str': 20000}  e.g. 'B08BHN9PK5'
details                           99.9%  {'dict': 20000}  e.g. "{'Package Dimensions': '10.31 x 8.5 x 1.73 inches; 14.82 Ounces', 'Item model nu"
store                             96.9%  {'str': 19376, 'NoneType': 624}  e.g. 'GiveGift'
features                          56.0%  {'list': 20000}  e.g. "['Drawstring closure', 'Machine Wash']"
videos                            10.8%  {'list': 20000}  e.g. '[{\'title\': "HONEST Review: RONNOX Women\'s 3-Pairs Calf Tube Sleeves", \'url\': \'ht'
price                             10.5%  {'NoneType': 17900, 'float': 2100}  e.g. '29.81'
description                        9.1%  {'list': 20000}  e.g. '["Slip on the Women\'s Mento and you\'re ready to hit the beach. This thong sandal'
categories                         0.0%  {'list': 20000}  e.g. ''
bought_together                    0.0%  {'NoneType': 20000}  e.g. ''

parseable price: 2100/20000 = 10.5%
```

With `--n 200000`: `parseable price: 16461/200000 = 8.2%`

### Amazon_Fashion.jsonl.gz (reviews)

```
data/raw/Amazon_Fashion.jsonl.gz: 20000 records read

field                        non-null %  types / example
rating                           100.0%  {'float': 20000}  e.g. '5.0'
title                            100.0%  {'str': 20000}  e.g. 'Pretty locket'
asin                             100.0%  {'str': 20000}  e.g. 'B00LOPVX74'
parent_asin                      100.0%  {'str': 20000}  e.g. 'B00LOPVX74'
user_id                          100.0%  {'str': 20000}  e.g. 'AGBFYI2DDIKXC5Y4FARTYDTQBMFQ'
timestamp                        100.0%  {'int': 20000}  e.g. '1578528394489'
helpful_vote                     100.0%  {'int': 20000}  e.g. '3'
verified_purchase                100.0%  {'bool': 20000}  e.g. 'True'
text                             100.0%  {'str': 20000}  e.g. 'I think this locket is really pretty. The inside back is a solid silver depressi'
images                             9.4%  {'list': 20000}  e.g. "[{'small_image_url': 'https://m.media-amazon.com/images/I/B1jcWV3I+pS._SL256_.jp"
```

### modcloth_final_data.json

```
data/raw/modcloth_final_data.json: 20000 records read

field                        non-null %  types / example
item_id                          100.0%  {'str': 20000}  e.g. '123373'
size                             100.0%  {'int': 20000}  e.g. '7'
category                         100.0%  {'str': 20000}  e.g. 'new'
user_name                        100.0%  {'str': 20000}  e.g. 'Emily'
fit                              100.0%  {'str': 20000}  e.g. 'small'
user_id                          100.0%  {'str': 20000}  e.g. '991571'
length                            99.9%  {'str': 19988}  e.g. 'just right'
quality                           99.9%  {'int': 19981}  e.g. '5'
height                            98.7%  {'str': 19732}  e.g. '5ft 6in'
bra size                          93.7%  {'str': 18738}  e.g. '34'
cup size                          93.4%  {'str': 18689}  e.g. 'd'
review_summary                    66.4%  {'str': 13275}  e.g. 'Too much ruching'
review_text                       66.4%  {'str': 13275}  e.g. 'I liked the color, the silhouette, and the fabric of this dress. But the ruching'
hips                              65.7%  {'str': 13146}  e.g. '38'
shoe size                         30.6%  {'str': 6116}  e.g. '9.00'
shoe width                        19.8%  {'str': 3964}  e.g. 'wide'
bust                              14.1%  {'str': 2813}  e.g. '36'
waist                              4.5%  {'str': 897}  e.g. '29'
```

### renttherunway_final_data.json

```
data/raw/renttherunway_final_data.json: 20000 records read

field                        non-null %  types / example
fit                              100.0%  {'str': 20000}  e.g. 'fit'
user_id                          100.0%  {'str': 20000}  e.g. '420272'
item_id                          100.0%  {'str': 20000}  e.g. '2260466'
review_text                      100.0%  {'str': 20000}  e.g. 'An adorable romper! Belt and zipper were a little hard to navigate in a full day'
category                         100.0%  {'str': 20000}  e.g. 'romper'
size                             100.0%  {'int': 20000}  e.g. '14'
review_date                      100.0%  {'str': 20000}  e.g. 'April 20, 2016'
rented for                       100.0%  {'str': 19998}  e.g. 'vacation'
review_summary                   100.0%  {'str': 20000}  e.g. 'So many compliments!'
rating                           100.0%  {'str': 19994, 'NoneType': 6}  e.g. '10'
height                            99.6%  {'str': 19924}  e.g. '5\' 8"'
age                               99.5%  {'str': 19898}  e.g. '28'
body type                         92.5%  {'str': 18491}  e.g. 'hourglass'
bust size                         90.5%  {'str': 18100}  e.g. '34d'
weight                            84.2%  {'str': 16844}  e.g. '137lbs'
```

### meta_Clothing_Shoes_and_Jewelry.jsonl.gz

```
data/raw/meta_Clothing_Shoes_and_Jewelry.jsonl.gz: 20000 records read

field                        non-null %  types / example
title                            100.0%  {'str': 20000}  e.g. "BALEAF Women's Long Sleeve Zip Beach Coverup UPF 50+ Sun Protection Hooded Cover"
average_rating                   100.0%  {'float': 20000}  e.g. '4.2'
rating_number                    100.0%  {'int': 20000}  e.g. '422'
categories                       100.0%  {'list': 20000}  e.g. "['Clothing, Shoes & Jewelry', 'Women', 'Clothing', 'Swimsuits & Cover Ups', 'Cov"
details                          100.0%  {'dict': 20000}  e.g. "{'Department': 'womens', 'Date First Available': 'April 3, 2022'}"
parent_asin                      100.0%  {'str': 20000}  e.g. 'B09X1MRDN6'
images                           100.0%  {'list': 20000}  e.g. "[{'thumb': 'https://m.media-amazon.com/images/I/31zPYU+UkVL._AC_SR38,50_.jpg', '"
store                             99.7%  {'str': 19946, 'NoneType': 54}  e.g. 'BALEAF'
main_category                     98.6%  {'str': 19712, 'NoneType': 288}  e.g. 'AMAZON FASHION'
features                          94.9%  {'list': 20000}  e.g. "['90% Polyester, 10% Spandex', 'Zipper closure', 'Machine Wash', 'Long sleeve su"
price                             54.2%  {'float': 10846, 'NoneType': 9154}  e.g. '31.99'
description                       52.2%  {'list': 20000}  e.g. "['Unwind, leave your worries behind, and simply relax and enjoy the comfort of t"
videos                            33.6%  {'list': 20000}  e.g. '[{\'title\': "Women\'s UPF 50+ Front Zip Beach Coverups with Pockets", \'url\': \'http'
subtitle                           0.0%  {'NoneType': 5, 'str': 3}  e.g. 'Apparel'
bought_together                    0.0%  {'NoneType': 20000}  e.g. ''
author                             0.0%  {'NoneType': 8}  e.g. ''

parseable price: 10846/20000 = 54.2%
```

### Clothing_Shoes_and_Jewelry.jsonl.gz (reviews)

```
data/raw/Clothing_Shoes_and_Jewelry.jsonl.gz: 20000 records read

field                        non-null %  types / example
rating                           100.0%  {'float': 20000}  e.g. '3.0'
title                            100.0%  {'str': 20000}  e.g. 'Arrived Damaged : liquid in hub locker!'
asin                             100.0%  {'str': 20000}  e.g. 'B096S6LZV4'
parent_asin                      100.0%  {'str': 20000}  e.g. 'B09NSZ5QMF'
user_id                          100.0%  {'str': 20000}  e.g. 'AFKZENTNBQ7A7V7UXW5JJI6UGRYQ'
timestamp                        100.0%  {'int': 20000}  e.g. '1677938767351'
helpful_vote                     100.0%  {'int': 20000}  e.g. '0'
verified_purchase                100.0%  {'bool': 20000}  e.g. 'True'
text                             100.0%  {'str': 20000}  e.g. 'Unfortunately Amazon in their wisdom (cough, cough) decided to ship the snowsuit'
images                             9.3%  {'list': 20000}  e.g. "[{'small_image_url': 'https://m.media-amazon.com/images/I/710WrjJi+hL._SL256_.jp"
```

**Rebuilt 2026-10-27 (round 7): no two-type titles.** `02` also drops titles that name two of our types (except T-shirt + shirt)
or a type we do not model (jumpsuit, romper, overalls, poncho, vest, scarf, belt, set / outfit / 2-piece, tracksuit, sweatsuit,
bodysuit): their category was a guess ("Men's Dress Vest" → dress). Pass 1 drops: kids 62,654, two types 61,262, non-garment
31,416, non-daywear 28,420; 323,524 left, 64,562 with ≥ 10 reviews. 4,000 listings, 175,039 reviews, median 28 per listing, colour
found 14.3%. Category mix: tshirt 837 · shirt 823 · dress 580 · pants 501 · jacket 424 · sweater 231 · shorts 223 · skirt 140 ·
hoodie 120 · jeans 78 · polo 43. Under $3: one $0.99 dress. Stable sampling kept 3,151 listings and replaced 849.
