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

**Proposal (needs lead decision, `PLAN.md` §15.2):** switch to `Clothing_Shoes_and_Jewelry`
(`meta_Clothing_Shoes_and_Jewelry.jsonl.gz` 4.1 GB, `Clothing_Shoes_and_Jewelry.jsonl.gz` 7.1 GB; same UCSD folders, both
links checked). Same schema family, so `02`–`06` should run unchanged; re-run `01` on it first to confirm.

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
