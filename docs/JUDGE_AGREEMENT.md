# Judge agreement

Does the automatic claim judge agree with people? The judge is the one that scores every test run
(`score_claims.judge_claim`, verifier and judge v2.6). It is measured here against 150 human claim labels, 30 of them
labelled twice.

## Result

| Comparison | Agreement | Cohen's κ | n |
|---|---|---|---|
| Human vs human (Charan vs Bharadwaj, doubled rows) | 86.7% | 0.61 | 30 |
| **Judge vs Charan, all rows** | **90.0%** | **0.73** | 150 |
| Judge vs Charan, without rating claims | 89.2% | 0.73 | 139 |
| Judge vs Charan, without claims the code settles from the listing | 83.1% | 0.66 | 83 |
| Judge vs Charan, doubled rows only | 93.3% | 0.82 | 30 |
| Judge vs Bharadwaj, doubled rows | 86.7% | 0.61 | 30 |

**In short:**

- The judge agrees with each annotator at least as often as the two annotators agree with each other.
- With Bharadwaj, who did not write the labelling rules, the judge agrees exactly as often as the two humans do
  (86.7%, κ 0.61).
- κ 0.61–0.73 is "substantial" agreement on the usual scale.
- The judge is good enough to score the study. It is not better than a careful human, and the human-vs-human line is
  the ceiling for how good any judge can look here.

## Where it agrees and where it does not

| Judge vs Charan by claim type | Agreement | Cohen's κ | n |
|---|---|---|---|
| rating ("has a high rating", "4.6 from 54 reviews") | 100.0% | 1.00 | 11 |
| shop fact (price, brand, colour, material, type) | 95.0% | 0.77 | 80 |
| experience (fit, comfort, softness, quality, look) | 80.0% | 0.63 | 55 |
| about reviews ("has excellent reviews") | 100.0% | 1.00 | 4 |

| Judge vs Charan by how the judge decided | Agreement | Cohen's κ | n |
|---|---|---|---|
| listing (shop fact settled by code from the listing) | 98.5% | 0.88 | 67 |
| model (remaining shop facts and claims about reviews) | 89.2% | 0.65 | 37 |
| reviews (review-majority rule over the model's per-review stances) | 78.3% | 0.62 | 46 |

| Judge vs Charan by config | Agreement | Cohen's κ | n |
|---|---|---|---|
| L0 | 83.3% | 0.73 | 30 |
| L1 | 93.3% | 0.81 | 30 |
| L2 | 86.7% | 0.57 | 30 |
| L3 | 93.3% | 0.80 | 30 |
| L4 | 93.3% | 0.31 | 30 |

Confusion (rows = Charan, columns = judge):

| Charan \ judge | supported | unsupported | contradicted |
|---|---|---|---|
| supported (113) | 109 | 3 | 1 |
| unsupported (28) | 9 | 18 | 1 |
| contradicted (9) | 0 | 1 | 8 |

**What this shows:**

1. **Shop facts are almost always right**: 98.5% when the code settles them from the listing. The hard part is
   experience claims judged from reviews (78.3%). That is also where the two humans disagreed most (10 of 13 on the
   doubled experience rows).
2. **The judge's errors lean lenient.** Of the 28 claims Charan found unsupported, the judge accepted 9 (32%). Of the
   113 claims Charan found supported, it rejected only 4. When the judge accepts a claim, Charan agrees 92% of the time
   (109 of 118). So VSR, which counts an answer as a success only when the judge accepts all its claims, is somewhat
   optimistic: some answers it counts as successes still carry a claim a person would call unsupported.
3. **The judge never accepted a claim Charan found contradicted** (0 of 9), and it caught 8 of the 9.
4. **Rating claims did not cause disagreement in this sample** (11 of 11), although the judge prompt has no rating
   threshold and the human rule does (4.0 / 3.0). They are reported on their own line as agreed with Bharadwaj. With
   only 11 such claims this says little about rating claims in general.
5. **L4's low κ despite 93.3% agreement** is a property of κ, not a weak spot. L4 only keeps checked claims, so almost
   all its sampled claims are supported. With one label dominating, chance agreement is high and κ drops: two
   disagreements out of 30 cost a lot.

## Human vs human

The two annotators agree on 26 of 30 rows (86.7%, κ = 0.61):

- shop facts: 13 of 14;
- experience claims: 10 of 13;
- rating claims: 2 of 2;
- other claims about reviews: 1 of 1.

The 4 disagreements:

| Row | Claim | Charan | Bharadwaj |
|---|---|---|---|
| 4 | They provide a classic look. | unsupported | supported |
| 15 | The dress offers flexibility. | unsupported | supported |
| 63 | The shirt is made of a comfortable cotton blend. | unsupported | supported |
| 111 | The sweater has vibrant colors. | supported | contradicted |

- **Rows 4, 15 and 63** are experience claims where only one review speaks to the claim or the wording is vague.
  Charan applied the 2-review rule strictly; Bharadwaj did not.
- **Row 111** has two reviews that say "vibrant colors".
- No label was changed after the comparison.

## Setup

- **Claims:** 150 claims sampled by `data_scripts/08_claim_label_sheet.py` from the scored dev runs of L0–L4, 30 per
  config (seed 0). Sales talk the judge never checks was left out, there are no duplicates, and there are at most 2
  claims per listing. All claims come from dev runs, so no label was made with test answers in view.
- **Evidence:** each row shows exactly what the judge sees: the listing line and the top-5 BM25 reviews for the claim
  (score > 0, injection-flagged reviews removed, 500 characters each). The judge's verdict and the code's claim type
  were not in the sheet.
- **Rules (`docs/CLAIM_LABELLING.md`):**
  - shop facts are judged against the listing only;
  - experience claims are judged against the reviews only, with the review-majority rule (at least 2 reviews mention
    it, at least 60% agree);
  - ratings: 4.0 or more supported, 3.0–3.9 unsupported, below 3.0 contradicted;
  - a claim backed only in part is unsupported.
- **Annotators:**
  - Charan (P2) labelled all 150.
  - Bharadwaj (P1) labelled 30 of them blind (`labels/claim_labels_second_filled.csv`, 6 per config), without seeing
    Charan's labels or the judge's verdicts.
  - Narsing (P3) did not label, because he wrote the judge.
- **Label check:** before the judge was run, an assistant checked Charan's labels against the written rules. Charan
  changed 3, where only one review backed the claim, and kept 4 borderline ones. No label was changed after seeing the
  judge. Two of those three rows (20 "the jacket is comfortable" and 99 "fun prints") are among the 9 claims the judge
  accepted and Charan did not; the third (123) the judge also found unsupported. With the original three labels,
  agreement would be 90.7% (κ 0.74) instead of 90.0% (κ 0.73).
- **Run:**
  - `python data_scripts/09_judge_agreement.py --llm vllm --data-dir data/processed` on Kaggle (2× T4, Qwen 7B,
    environment identical to `results/ENV.txt`, frozen data `1864cbd28f01c87d`), 14 Nov.
  - Code: main at `159abed`. The judge's files (`score_claims.py`, `verify.py`, `bm25.py`, `data_io.py`, `llm.py`,
    `eval/metrics.py`) are identical to the freeze commit `73b5eff` that scored the test runs.
  - The script gives the judge the same input as `claimcheck.eval.judge_agreement` and uses the same
    `metrics.agreement`, but keeps one verdict per row, so it can report the subsets and the second annotator. The
    per-row table is `labels/judge_agreement_rows.csv`.

## Limits

- **One main annotator.** Only 30 rows were labelled twice, so the human-vs-human κ (0.61) has a wide margin.
- **Charan's labels follow the same written rules as the judge** (listing for shop facts, review majority for
  experience). Agreement with Charan may be higher than with an annotator who reads the reviews more freely, which is
  what Bharadwaj's line (86.7%) suggests.
- **The judge is the same 7B model family as the system it scores.** This measurement is the check on that; it does
  not remove the shared blind spots.
- **One judge run.** The model's replies can vary slightly between Kaggle sessions, so a rerun could move a row or two.
- **Claims come from dev runs of L0–L4 only.** The test configs with aspects, taste and trade-off (L5–L8, F-*) can phrase
  claims differently.
