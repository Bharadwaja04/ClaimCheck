# Claim labelling guide (human labels for judge agreement)

Sheets (built by `data_scripts/08_claim_label_sheet.py` from the scored dev runs L0–L4, seed 0):

- `labels/claim_labels.csv`: 150 claims, 30 per config. Labelled by Charan (P2).
- `labels/claim_labels_second.csv`: 30 of the same rows (6 per config, `double = 1` in the main sheet). Labelled
  **independently** by a second person: do not look at the other annotator's labels.

Each row shows the claim, the LISTING line and up to 5 reviews (`[R1]`–`[R5]`). This is exactly what the judge sees in
`judge_agreement`. Fill `human_label` with one of `supported`, `unsupported`, `contradicted`.

## Rules

1. **Use only what the row shows.** Do not open Amazon, the results files or the judge's verdicts (that would leak
   the model's answer into the gold label).
2. **Shop facts are checked against the LISTING only:** price and budget ("costs under $23"), brand, colour, material,
   closure, sleeve, category or type, product name, and other plain facts printed in the title or features. If the
   title or features use an experience word ("fits true to size", "stretchy", "lightweight", "oversized", "business
   casual"), rule 3 wins: decide it from the reviews.
   - Listing says it: `supported`.
   - Listing says something else (another price, brand or colour): `contradicted`.
   - Listing does not say: `unsupported`. Reviews never decide a shop fact.
3. **Experience claims are checked against the REVIEWS only:** fit and size, comfort, softness, stretch, warmth,
   durability, quality, look and style. Marketing words in the listing ("soft and stretch", "slim fit") do not count.
   - Count only the reviews that speak to the claim.
   - At least 2 of them, and at least 60% agree: `supported`.
   - At least 2 of them, and at least 60% say the opposite: `contradicted`.
   - Fewer than 2, or a split: `unsupported`.
   - This follows the 30 Oct decision (majority of reviews decides), with the numbers Bharadwaj confirmed on 11 Nov:
     at least 2 reviews mention the claim, at least 60% agree, 5 reviews per claim. The verifier and judge use the
     same rule.
4. **Claims about ratings** ("has a high rating") use the listing's rating. 4.0 or higher: `supported`. 3.0–3.9:
   `unsupported`. Below 3.0: `contradicted`. If the claim states a number ("4.6 from 54 reviews"), it must match the
   listing.
5. **Claims about reviews** ("some reviews mention issues with the fabric") use the reviews shown, with the counting
   rule in 3.
6. **Partly backed is `unsupported`.** If one part is backed and another is not ("soft and comfortable" with only
   softness backed), label the whole claim `unsupported`. If one part is clearly false, label it `contradicted`.
7. When unsure, choose `unsupported` and write why in your notes. Do not change a label after seeing model results.

Agreement between the two annotators on the 30 doubled rows is reported in `docs/JUDGE_AGREEMENT.md` together with the
judge-vs-human agreement and Cohen's κ.
