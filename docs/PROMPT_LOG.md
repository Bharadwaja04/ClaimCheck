# Prompt log (P3)

Every prompt change: **what failed → what changed → result before / after**. Tuning uses only the `dev` split
(practice fixtures until the real data is frozen), never `test` or `sealed`. Model for all runs: vLLM 0.32.0,
`Qwen/Qwen2.5-7B-Instruct-AWQ`, temperature 0, seed 0 (`results/ENV.txt`).

How runs are inspected: `CLAIMCHECK_TRACE=<file>` saves every prompt and raw model reply (see `llm.py`).

---

## 2026-10-25 · verify.py · EXTRACT and VERIFY → v1

**Data:** `tests/fixtures`, dev split (6 queries), config L4, dense retriever. Baseline run: 24 Oct 2026, git `c19cdd1`.

### What failed (baseline, v0 prompts)

28 claims verified across 5 recommend runs. All replies were valid JSON. Problems found by reading every trace:

1. **"contradict" when reviews are silent.** The v0 definition included "or reviewers disagree", and the model used
   contradict for claims the reviews never mention:
   - "The shirt does not have any logos or prints." (no review mentions logos) → contradict
   - "The polo shirt is minimal and black." (a review says "minimal", none mentions colour) → contradict
   - "It is plain black without any logo." (a review says "no logo") → contradict
2. **Opinions extracted and verified.** "The Supima cotton crew t-shirt is the best fit for the shopper's request."
   was extracted and judged **support**, so an opinion reached the final answer as if verified.
3. **Shop facts checked against reviews.** "The polo shirt is from GAP.", "Uniqlo produces the t-shirt.",
   "…a good price point of $9.5" → always insufficient: brand and price live in the listing, not in reviews.
   One wasted model call each.
4. **Too many claims.** `extract_claims` keeps the first 6. Extracted per query: 10, 7, 6, 4, 8, so 7 claims were
   never checked (q01: 4, q02: 1, q06: 2), including q01's "suitable for more dressed-up occasions", which a review
   supports. *(Corrected 26 Oct: first logged as 4, counting q01 only.)*
5. **Confidence carries no information.** Every verdict was 0.8 (0.9 once), or 0.0 for insufficient.

Baseline counts (L4, 28 verified claims): support 18 · contradict 5 · insufficient 5.
Of the 5 contradicts, 3 are wrong (problem 1) and 2 were verdicts on opinions. 10 of the 28 claims were opinions,
statements about reviews, or shop facts that reviews cannot check: 4 opinions/review statements, 3 brand/price, and 3
material claims ("made from cotton" ×3). *(Corrected 26 Oct: first logged as 7; the material claims were missed.)*

### What changed

- **EXTRACT:** keep only experience claims (fit, comfort, softness, thickness, durability, washing, quality, look);
  do not list shop facts, opinions/recommendations, or statements about reviews; at most 6, most important first;
  one worked example.
- **VERIFY:** support needs every part backed and no review saying the opposite; contradict only when a review
  explicitly states the opposite (or reviews disagree with each other); "Silence is NEVER contradict"; defined
  confidence scale (0.9 near-verbatim, 0.6 clearly implied, 0.3 unsure).
- Unchanged: function signatures, `[[TASK:...]]` first lines, untrusted-data warning, JSON reply format.

### Result after (re-run 25 Oct 2026, git `d5c736b`, same data and settings)

| Check | Before (v0) | After (v1) |
|---|---|---|
| "no logos or prints" (reviews silent) | contradict | not extracted (see "new problems") |
| "minimal and black" (only "minimal" backed) | contradict | not extracted (colour is a shop fact) |
| Wrong "contradict" verdicts | 3 | **0** (the one contradict, "runs true to size" vs review "Runs small", is correct) |
| "best fit for the shopper's request" | extracted → support | **not extracted** |
| opinion / review-statement / shop-fact claims extracted | 10 of 28 | **2 of 14** ("fits the shopper's request perfectly", "It is a good price point." → both insufficient, dropped) |
| claims extracted / checked (all queries) | 35 / 28 (7 dropped) | 14 / 14 |
| "The t-shirt is durable." (must stay) | support | **support** (0.9) |
| q05 "thin and see-through" (must stay) | support | **support** (0.9) |
| Verdict counts (support / contradict / insufficient) | 18 / 5 / 5 | 10 / 1 / 3 |
| Confidence values seen | 0.0, 0.8, 0.9 | 0.0, 0.6, 0.9 (now varies) |
| Actions correct (q01–q06) | 5 of 6 | 5 of 6 (unchanged; same products chosen) |
| Valid JSON | 44 / 44 | 30 / 30 |
| LLM calls for the 6 queries | 44 | 30 (fewer claims to verify) |

### New problems found in the v1 run

1. **Invented claims, copied from the prompt's example.** The example in EXTRACT mentions "runs true to size".
   In q02 and q05 the model extracted "The t-shirt runs true to size." although the answer never says it.
   q02: judged support (review "True to size…") and **added to the final answer**, so the shopper sees a claim the
   assistant never made. q05: judged contradict (review "Runs small.") and dropped. Extraction must only list what the
   answer actually states.
2. **Under-extraction.** q01's answer says "no logo" and "can be dressed up or down"; neither was extracted, because
   the v1 rule lists look/style claims too narrowly and "no logo" reads like a product fact.
3. **Chatter after the JSON.** One EXTRACT reply added a trailing note and stray ``` after the JSON. It still
   parsed (`extract_json` takes the first object), but the prompt should say "no text after the JSON".
4. **Same prompt, different answer across sessions.** The SELECT prompt was unchanged, yet 4 of 5 `select_listing`
   answers differ in wording between the 24 Oct and 25 Oct runs (same products chosen). Temperature 0 and seed 0 did
   not make the runs identical across Kaggle sessions. Cause not yet verified (candidates: GPU kernel / batching
   non-determinism, vLLM compile cache). Consequence: before/after comparisons mix prompt effects with run-to-run
   noise. Raised with the team; official comparisons should run all configs on the same frozen code and environment.

---

## 2026-10-25 · verify.py · EXTRACT → v2

**What failed (v1):** invented claims copied from the prompt's own example ("runs true to size" in q02 and q05),
under-extraction of look/style claims ("no logo", "can be dressed up or down" in q01), chatter after the JSON.

**What changed:**
- "Use ONLY what the ANSWER says. Never add a claim the ANSWER does not state, not from the example below and not
  from your own knowledge."
- Example replaced by a different product (a wool jacket: "keeps you warm", "the zip feels cheap"), so its wording
  cannot match a t-shirt answer.
- Look and style now spelled out: "plain or no logo, can be dressed up or down, smart or casual look".
- Opinions list adds "fits your request"; reviews list adds "high rating".
- "Reply with ONLY the JSON object, no text after it."
- VERIFY unchanged (v1 worked on this evidence).

### Result after (re-run 25 Oct 2026, git `479eca9`)

Claims are compared with the answer text of the same run (answers vary between sessions, v1 problem 4).

| Check | v1 | v2 |
|---|---|---|
| Claims not stated in the answer ("runs true to size" in q02/q05) | 2 | **0** (q06's "fits true to size" is in that run's answer) |
| q01 look/style claims extracted | no | **yes** ("suitable for both casual and more dressed-up occasions") |
| Opinion / review-statement / shop-fact claims extracted | 2 of 14 | 2 of 12 ("worth the investment", "good price point of $9.5") |
| Chatter after JSON in EXTRACT replies | 1 | 0 |
| **EXTRACT replies with broken JSON (closing `}` missing)** | 0 of 5 | **4 of 5** |
| Claims actually verified | 14 | **2** (only q04) |
| Final answers with no checked claims (title, brand, price only) | 0 of 5 | **4 of 5** |
| Actions correct (q01–q06) | 5 of 6 | 5 of 6 |
| LLM calls for the 6 queries | 30 | 18 |

**What went wrong:** in 4 of 5 EXTRACT replies the model stopped right after the closing `]`, e.g.
`{"claims":["It offers a premium feel.","It is both durable and soft.", ...]` with no final `}`. `extract_json`
cannot parse the object, falls back to the inner array and returns a plain list; `extract_claims` expects a dict, so it
returns no claims. Those runs then skip verification and recommend with an answer stripped to title, brand and price.
The likely trigger is the new last line "Reply with ONLY the JSON object, no text after it", which v0 and v1 did not
have (neither ever lost the brace). Not verified; the code path is confirmed by running `extract_json` on the reply.

**What v2 got right:** extraction is now faithful (no claim taken from the example, look/style claims found).

Side finding: the `json_log` counter in `llm.py` (used for the JSON failure rate in SPEED.md) counts this case as a
success, because a list is valid JSON. The real failure rate for structured replies can be higher than reported.

---

## 2026-10-25 · verify.py · EXTRACT → v2.1 (+ code fix)

**What failed (v2):** 4 of 5 EXTRACT replies lost the closing `}`, so no claims were checked.

**What changed:**
- `extract_claims` now also accepts a plain list of strings (what `extract_json` returns when the closing `}` is
  missing). Checked offline: the broken v2 reply now yields its claims; a normal reply and garbage behave as before.
  Signature unchanged.
- EXTRACT: last line back to the v0/v1 wording "Reply with ONLY JSON: {"claims":["..."]}"; the rest of v2 kept.
- Not done: the JSON failure counter still counts a list as success (noted for a later SPEED.md re-measure).

### Result after (re-run 25 Oct 2026, git `1c9d04e`)

| Check | v2 | v2.1 |
|---|---|---|
| EXTRACT replies missing the closing `}` | 4 of 5 | 3 of 5 (restoring the old last line did not stop it) |
| Claims actually verified | 2 | **12** (the code fix recovers them) |
| Final answers with no checked claims | 4 of 5 | **0 of 5** |
| Claims not stated in the same run's answer | 0 | **0** |
| Look/style claims found in q01 | yes | **yes** ("suitable for both casual and more dressed-up occasions" → support 0.9) |
| Opinion / review-statement / shop-fact claims | 2 of 12 | **0 of 12** pure ones; 2 mixed claims carry a colour or material part ("plain black t-shirt without any logo", "made of soft cotton") |
| Wrong "contradict" verdicts | (none verified) | **0** (no contradicts at all) |
| "durable" and "thin and see-through" supported when extracted | — | **yes / yes** (0.6 / 0.9) |
| Verdict counts (support / contradict / insufficient) | 2 / 0 / 0 | 10 / 0 / 2 |
| Actions correct (q01–q06) | 5 of 6 | 5 of 6 |
| LLM calls for the 6 queries | 18 | 28 |

### Remaining issues (carried to task 4, real dev data)

1. **The model still drops the closing `}`** in most EXTRACT replies. The code now tolerates it, so no claims are
   lost, but the root cause is not understood. Watch for it in other prompts too.
2. **Verifier slightly too strict on paraphrases** (the brief's "over-abstaining" risk), 2 of 12:
   - "It lasts longer." vs review "Slightly pricey but lasts." → insufficient (arguably support).
   - "It offers a smart and professional look suitable for work." vs "Smart casual and minimal…" and
     "Good for office casual." → insufficient (arguably support).
3. **"Every part must be backed" not always applied:** "It is a premium quality, plain black t-shirt without any
   logo." → support, although no review mentions the colour (colour is true in the listing, so harmless here).
4. **Compound claims** ("It is both durable and soft.") make the all-parts rule harder; consider asking EXTRACT
   for one property per claim.
5. **Run-to-run variation:** this run's `select_listing` answers match the 24 Oct run word for word, while the two
   25 Oct runs before it differed. So at least two answer variants appear across sessions for unchanged prompts.

### Correction and decision on the missing `}` (25 Oct)

Counting closing brackets in every reply of the four runs: v0 and v1 never dropped one (0 of 5 EXTRACT replies each;
one v1 reply had a note after a complete object). It started with the v2 EXTRACT wording (4 of 5) and continued in
v2.1 (3 of 5), so restoring the old last line was not the fix. Only EXTRACT is affected; tool_search, select_listing
and verify_claim replies were always complete. The exact trigger inside the v2 wording is unknown.

Decision: keep v2.1 (going back to v0 would bring back the wrong verdicts and opinion claims) and handle the format
problem in code; judge the prompt wording again on the real dev data, where 60+ queries give a real rate.

Code change in `llm.py` (all prompts benefit):
- `extract_json` now closes brackets the reply left open (strings respected) before falling back to the inner list.
  Offline checks: the broken v2 reply, a VERIFY reply missing `}`, a `}` inside a string and a reply cut inside a
  string all parse to the object; unbalanced text and garbage still return None. A reply cut mid-sentence yields a
  cut claim, so repaired replies are counted.
- `generate_json` logs `first_ok` / `final_ok` as "got an object" (a bare list or None is a failure) plus a
  `repaired` flag; `--speed` reports how many replies parsed only after the repair.

### Summary of task 3 (v0 → v2.1, L4, practice data)

| | v0 | v2.1 |
|---|---|---|
| Wrong "contradict" verdicts | 3 | 0 |
| Opinion / review-statement / shop-fact claims | 10 of 28 | 0 of 12 pure (2 mixed) |
| Claims dropped by the 6-claim limit | 7 | 0 |
| Actions correct (action = expected) | 5 of 6 (q04 needs O) | 5 of 6 |
| Answers whose final text keeps checked claims | 5 of 5 | 5 of 5 |
| LLM calls for 6 queries | 44 | 28 |

6 practice queries show the obvious failures are fixed; they are not a quality measurement. Next: tune on the frozen
real dev data (task 4) and measure against human labels.

**Limit:** 6 practice queries only show whether the obvious failures are fixed. Real tuning follows on the frozen
dev data (task 4).

---

## 2026-10-26 · eval/score_claims.py · judge gets its own claim extraction (+ crash fix)

**What failed:** found while auditing task 3. The judge (`score_claims.py`) called `verify.extract_claims`, so the
v2.1 EXTRACT prompt, written for the verifier, also decided what the judge checks. v2.1 skips shop facts and claims
about reviews, so the judge would never check them. Those claims appear mostly in the free-text answers of L0–L3
(e.g. L3 q01: "…within your budget and has excellent reviews"), while L4+ print brand and price from the listing. The
baselines would look more honest than they are and the measured effect of verification (H2, H3) would shrink. No
official scoring had run yet. Also: a judge reply that parsed as a list crashed `judge_run`
(`AttributeError: 'list' object has no attribute 'get'`), and `judge_agreement.py` showed the judge a shorter
listing text than scoring does, so agreement would be measured on a different input.

**What changed:**
- New `JUDGE_EXTRACT` prompt in `score_claims.py` (first line `[[TASK:extract_claims]]`): every checkable claim about
  the product (shop facts incl. category and rating, experience claims, claims about reviews), one property per claim;
  skips pure opinions and statements about the shopper's request ("within your budget", "not from Nike"), which the
  judge cannot check without the query and which the constraint metrics already score. Limit 12 claims (was 6).
  The verifier keeps its own v2.1 EXTRACT.
- `JUDGE` verdict wording aligned with VERIFY v1 ("Silence is NEVER contradict", partial support = insufficient); FACT
  claims now also cover category and rating.
- Listing text shown to the judge adds category and rating; `listing_text()` is shared with `judge_agreement.py`.
- Non-dict judge replies no longer crash (both files).
- Not changed (needs all three, PLAN §15): an unreadable judge reply still counts as "unsupported". Proposal: record
  it as `judge_error` and report the count instead of charging it to the system.

**Checked offline:** prompt markers parse for MockLLM, list replies no longer crash, `make test` 62/63 (the Windows-only
launch-script test). **Not yet checked with the real model** — next: score L1, L3 and L4 practice runs on Kaggle.

### Judge check with the real model (26 Oct 2026, git `ba77e01`, fixtures dev, L1 / L3 / L4 scored)

104 judge calls (16 extractions, 88 claim verdicts). 6 extraction replies were missing the closing `}`; all parsed after
the `llm.py` repair, none crashed.

| Config | Recommend runs | Claims judged | Runs with ≥1 unsupported or contradicted claim |
|---|---|---|---|
| L1 | 6 | 25 | 2 (q02, q04) |
| L3 | 5 | 36 | 3 (q01, q05, q06) |
| L4 | 5 | 27 | 1 (q01) |

**It now catches what it should** (each checked by hand against listing and reviews):
- L3 q01 "The t-shirt has excellent reviews." → unsupported (v2.1 EXTRACT would have skipped it).
- L3 q05 "The t-shirt has positive reviews." → contradicted (reviews: "thin and see-through", "Runs small").
- L1 q04 "The t-shirt has a regular fit." → unsupported (B003 never says so; "regular fit" is in B001's title).
- L1 q02 "The T-Shirt Value Pack is plain." → unsupported (nothing in listing or reviews).
- Shop facts settled by the listing (brand, price, colour, material: support 1.0, no reviews needed); L4's checked
  claims all supported except one borderline case below.

**Judge mistakes found (3 of 88 verdicts, ~3%; small sample):**
1. L1 q02 "costs under $20." → contradicted, but the price is $9.5. Arithmetic slip; the same judge got
   "less than $20" ($15) and "$12 or less" ($9.5) right.
2. L3 q06 "The shirt is suitable for work." → unsupported, although a review says "Good for office casual".
   Same paraphrase strictness as the verifier.
3. L4 q01 "suitable for casual occasions" → unsupported (borderline: review "dresses up or down"). The extractor
   split "suitable for both casual and more dressed-up occasions" in two and only the dressed-up half matched. This
   one verdict is the only reason L4 q01 counts as failing.

**By design, not caught by the judge:** L1 q03's "suitable option for a linen-like shirt" and "under your budget / not
from Nike" are statements about the request; the constraint metrics catch them (q03's product violates the linen rule).

**Takeaways:** the judge now separates the configs as intended (L3: 3 of 5 runs flagged, L4: 1 of 5, and that one is
a judge mistake). Possible tweaks, to decide on the real dev data and against human labels, not on 6 queries:
skip price comparisons ("under $20") because the constraint metrics already check price; allow paraphrases ("office
casual" supports "suitable for work"); do not split one review-backed phrase into parts the review only implies.
Real reliability number: `judge_agreement` on Charan's 100–150 human labels.

---

## 2026-10-27 · First check on real dev data (unfrozen, `dev_check`)

**Data:** Charan's Kaggle dataset `maramcharanteja/claimcheck-data` before the freeze (dataset hash "unfrozen"), dev split
only (68 questions; test and sealed not opened). Configs L3 and L4, dense retriever, git `d4ae839`, then the judge on
both. Development run only: not an official result.

**Health:** 68/68 questions finished in both configs, no crashes. 15 of 52 EXTRACT replies (29%) and 0 of 383 other
replies were missing the closing `}`; all parsed after the `llm.py` repair (without it they would be failures).

| | L3 (no verifier) | L4 (verifier) |
|---|---|---|
| Recommend / abstain | 52 / 16 | 42 / 26 |
| LLM calls per question | 1.8 | 4.6 |
| Judge: recommend answers with ≥1 unsupported/contradicted claim | **45 of 52 (87%)** | **20 of 42 (48%)** |
| Judge verdicts (supported / unsupported / contradicted) | 204 / 79 / 25 | 169 / 28 / 7 |

Same product in all 42 queries where both recommend. The verifier roughly halves flagged answers (H3 direction), and
turns 10 L3 recommendations into abstentions (H3's cost side). Whether those 10 abstentions are right needs the gold
labels; most are constraint and taste questions, so most are probably wrong (over-abstaining).

**Problems found (reading the traces):**
1. **Judge checks FACT claims against reviews.** Brand and material claims printed by the code from the listing were
   judged contradicted because a review disagreed: "The shirt is from Liquid Blue brand." (review: "bootleg tees"),
   "The jacket is Black Leather." / "…Real Lambskin." (review: "completely fake leather"), "The brand is BABEGO."
   (review: "the shirt I received was … a YITAN brand t-shirt"). PLAN §6 settles FACT claims by the listing, so these
   are judge errors that fail L4 for text the system took from the listing.
2. **Both extractors still let opinions through on real answers.** Verifier: 26 of 143 claims look like opinions
   ("provides good value for the money", "receives high praise for its quality"), 23 judged support and kept in the
   answer. Judge: "is a stylish option", "is a great gift for the holidays", "is a reliable option", "brings joy" →
   unsupported, failing the answer.
3. **Verifier still extracts shop facts, which drives abstentions.** 20 of 143 claims look like listing facts
   ("made of 100% cotton", "made in the USA or imported", "rated 4.5"), 15 → insufficient. In c0014 and c0098 every
   claim was a shop fact, so nothing was supported and L4 abstained.
4. **"Reviewers disagree ⇒ contradict" bites on real reviews.** With 10–100 reviews per product, fit claims ("It
   fits well") nearly always meet a "runs small" review and become contradict (c0009, c0077, c0080).

**Speed on real dev (`--speed`, L4, 104 calls):** mean 1.14 s/call (median 0.63 s); `select_listing` 3.61 s with
5,154-character prompts (fixtures: 1.83 s, 1,351 chars). JSON: 0 failures, 8 of 104 replies parsed only after the
bracket repair (7.7%, all EXTRACT).

**Next (must land before Charan's official L4 run, Wed 28 Oct noon, PLAN §15.4):** judge FACT claims from the
listing only; stronger opinion and shop-fact rules in both extraction prompts; re-run this check and compare.
Problem 4 is a labelling rule shared with the human labels, so it is raised with the team rather than changed alone.

### Task 5 · verifier sanity check on ModCloth / RentTheRunway fit labels (26 Oct 2026, run in the same dev_check)

`python -m claimcheck.eval.fit_verifier_eval --data-dir <claimcheck-data> --llm vllm --limit 200` with VERIFY v1:

| Gold label → verifier | support | contradict | insufficient | total |
|---|---|---|---|---|
| support | 123 | 25 | 17 | 165 |
| contradict | 5 | 29 | 1 | 35 |

- Accuracy 0.76 overall, 0.84 when the verifier decides; "insufficient" 9%.
- **Not broken:** recall is 75% on support and 83% on contradict; balanced accuracy 79% against 50% for a verifier
  that cannot tell them apart.
- **Careful with the headline number:** the set is 83% "support", so a verifier that always says support would score
  0.825 accuracy. Report balanced accuracy or per-class recall, not plain accuracy.
- Main error: 25 of 165 true "fits" claims judged contradict (15%), the same pattern as problem 4 above (one
  disagreeing review turns a claim into contradict). The labels are noisy by construction (a review need not repeat
  its own fit label), so this is a sanity check, not the verifier's quality number (that is judge agreement on
  human labels).

---

## 2026-10-27 · verify.py EXTRACT → v2.2 · score_claims.py JUDGE → v2, JUDGE_EXTRACT stricter

**What failed:** problems 1–3 of the first real-dev check above (judge using reviews for FACT claims; opinions and
shop facts getting through both extractors on real answers).

**What changed:**
- JUDGE v2: FACT claims (price, brand, colour, material, category, rating, size, what the product is) are decided only
  by the LISTING; "a reviewer saying it is fake, a different brand or a different material does NOT contradict a FACT
  claim".
- JUDGE_EXTRACT: explicit skip list for opinions and sales talk ("stylish option", "reliable option", "great gift",
  "perfect for the holidays", "good value for the money", "worth the price", "brings joy", "a must-have").
- EXTRACT v2.2 (verifier): shop facts spelled out (fabric content such as "100% cotton", where it is made, sizes
  offered) and the same opinion list; statements about ratings ("rated 4.5", "receives high praise") skipped.
- Unchanged: VERIFY v1, signatures, `[[TASK:...]]` first lines, untrusted-data warnings, JSON formats.
- Not changed (team decision): "reviewers disagree ⇒ contradict" (problem 4, confirmed by task 5).

**Checked offline:** prompts format, markers intact, `make test` 66/67 (Windows-only launch-script test).

### Result after (27 Oct 2026, git `278a717`, same dev_check, fresh Kaggle session)

| Check | Before (v2.1 / judge v1) | After (v2.2 / judge v2) |
|---|---|---|
| L4 recommend / abstain | 42 / 26 | 43 / 25 |
| L3 / L4 answers with ≥1 flagged claim | 45/52 · 20/42 | 41/52 · 18/43 |
| Fact claims (brand/material) judged contradicted in L4 | 5 | 2 |
| Judge flags on opinion-like claims (L3 · L4) | 24 · 11 | 20 · 9 |
| Opinion-like claims the verifier kept | 23 | 20 |
| Shop-fact-like claims sent to the verifier | 20 | 23 |
| EXTRACT replies missing `}` | 15/52 | 14/52 |
| Crashes | 0 | 0 |

**Reading:** small gains only. The judge fact rule helped (5 → 2), but the 7B model mostly ignores the longer skip
lists: claims listed word for word in the prompt still come out ("The dress is made of 100% cotton.", "It is made in
the USA or imported.", "They are a great gift for the holidays.", "It offers great value for money."). Of the 9 L4
abstentions that L3 answered, 4 (c0014, c0098, c0009, p005) are driven by shop-fact claims that come back
insufficient. Prompt wording has reached its limit here.

**Next (v2.3, proposed):** filter in code after extraction, the same way for every run: in `verify.extract_claims`
drop shop facts, opinions and statements about reviews; in `score_claims.judge_claims` drop opinions only (the judge
must still check facts and review statements). Deterministic, testable offline, signatures unchanged.

Run-to-run variation (v1 problem 4) means small differences are noise; look at the counts above, not single queries.

---

## 2026-10-27 · v2.3 · claim filter in code (`verify.claim_kind`)

**What failed:** v2.2's prompt lists were mostly ignored by the 7B model (see the v2.2 table).

**What changed (code, not prompts):**
- `verify.claim_kind(text)` sorts a claim into `opinion` (sales talk, statements about the shopper's request),
  `reviews` (about reviews or ratings), `fact` (shop facts the listing settles: fabric content, "made in", price,
  brand, rating, colour-only claims) or `experience`. Regex patterns, tuned on all 704 claims (171 verifier, 533
  judge) extracted in the two real-dev runs of 26/27 Oct.
- `extract_claims` (verifier) keeps only `experience` claims, then applies the 6-claim limit.
- `score_claims.judge_claims` drops only `opinion` claims; the judge still checks shop facts and review statements.
- Prompts unchanged (EXTRACT v2.2, JUDGE v2); signatures unchanged.

**Checked offline on the saved real-dev claims:**
- Verifier claims: 89 experience · 29 opinion · 25 reviews · 28 fact. Hand-read every dropped claim; kept-as-experience
  examples: "These shorts fit great.", "It is made from hypoallergenic, light, and warm alpaca wool." (mixed claims with
  an experience word stay). Dropped: "It is made of 100% cotton for comfort." (fabric percentage wins), "It fits your
  budget.", "Multiple reviews praise their fit.", "The shirt is from GAP.".
- Known limits: occasion claims like "perfect for the gym" count as opinion; "The sweater provides excellent warmth and
  is a great alternative to cashmere." is dropped whole although half of it is experience.
- Estimated effect, re-applying the filter to the 27 Oct L4 run (same verdicts, same policy): L4 recommend/abstain
  43/25 → 45/23 (c0014, c0098, p021 no longer abstain; c0076 now abstains because its only supported claim was the
  review statement "Some customers have reported issues with sizing and fit."). Judge, opinion claims removed: flagged
  answers L3 41/52 → 37/52, L4 18/43 → 15/43. The real run can differ: filtering before the 6-claim limit leaves room
  for more experience claims.
- `make test` 66/67 (Windows-only launch-script test).

### Result after (28 Oct 2026, dev_check L3 + L4, git `213f3e1` = v2.3 + v2.4, frozen data `1864cbd28f01c87d`)

| Check | v2.2 (27 Oct) | v2.3 + v2.4 (28 Oct) |
|---|---|---|
| L4 recommend / abstain | 43 / 25 | 46 / 22 |
| L3 / L4 answers with ≥1 flagged claim | 41/52 (79%) · 18/43 (42%) | 42/60 (70%) · 14/46 (30%) |
| Verifier claims that are opinion / reviews / fact | 20+ / 25 / 23 | 0 / 0 / 0 (all 95 are experience; the code filter guarantees it) |
| Judge flags on opinion-like claims (L3 · L4) | 20 · 9 | 0 · 0 (opinion claims are dropped in code before judging) |
| Crashes | 0 | 0 |

**Not a clean before/after:** the v2.2 runs used Charan's dev data before the freeze (L3 recommended 52); this run uses
the frozen data (L3 recommends 60, the same 60/8 as the official L3 run). Read the percentages, not the raw counts.

**What the run shows:**
- L3 is unchanged by v2.3/v2.4 (it never verifies). Its 60/8 matches the official L3 run: the two Kaggle sessions
  agreed on every action and every chosen product (68/68) this time.
- L4 verifier: 95 claims (57 support · 10 contradict · 28 insufficient), about 4.2 model calls and 4.3 s per question.
- L4 abstains 22: 8 have no candidate that passes the constraints (the same 8 as L3), 14 made claims of which none was
  supported. Re-including fabric-plus-comfort claims (v2.4) did not push L4 towards abstaining (25 → 22).
- Judge, all claims: L3 325 claims (242 supported · 35 contradicted · 48 unsupported); L4 186 (164 · 12 · 10). The
  flagged L4 claims are experience (15) and shop facts (7); none is a review or opinion statement.
- Speed on the frozen data: 1.46 s per call, 0 unreadable JSON replies (docs/SPEED.md). The fit-label check ran in the
  same session, but only its printed lines were in the log, not in the downloaded files, so it is not repeated here.

## 2026-10-27 · v2.4 · `claim_kind`: fit/feel words beat a fabric percentage

**What failed:** in v2.3 any claim with a percentage was a shop `fact`, so the verifier never checked the experience
half of a mixed claim. Found by running `claim_kind` over every sentence of the official L0/L3 dev answers (27 Oct,
text the patterns were not tuned on): "This Milumia shirt fits true to size and is made of 100% Polyester, ensuring a
comfortable and true-to-size fit." was dropped as a fact.

**What changed (code only; prompts and signatures unchanged):**
- New `_FIT_FEEL` list (fit, true to size, runs small/large, sizing, soft, comfort(able), stretch, breathable, warm,
  itchy, see-through, shrink, feel). A claim with a percentage is `fact` only when it has none of these words; otherwise
  the usual rule applies (shop-fact words without any experience word → `fact`, else `experience`).
- "light", "large", "size", "washable" are deliberately not in `_FIT_FEEL`: next to a percentage they are listing facts
  ("light blue, 100% polyester", "100% cotton, machine washable").
- `_OPINION` also catches "fits / meets the … requirement(s)" ("fits the red color requirement perfectly" had become
  `experience` with the new rule).
- `tests/test_verify.py`: 13 `claim_kind` cases taken from the real runs.

**Checked offline:**
- Saved real-dev claims (the 648 unique claims of the 26/27 Oct dev_check runs; 171 verifier, 533 judge): only 2
  change, both verifier claims, fact → experience: "It is made from a comfortable blend of 60% cotton and 40%
  polyester." (c0096) and "It is made of 100% cotton for comfort." (a001). Both got `insufficient` when they were
  verified in the 26/27 Oct L4 runs and L4 still recommended, so no L4 action should change on these. Judge claims:
  0 changes (the judge only drops `opinion`, and no saved claim became opinion).
- Official L0/L3 answer sentences (321): 22 change: 19 fact → experience (all comfort / softness / true-to-size
  statements next to a fabric percentage, read by hand: correct), 3 → opinion ("meets the white denim requirement",
  "fits the red color requirement", "well-suited for your requirements"). These are whole sentences; the verifier sees
  the shorter extracted claims, so the real effect is smaller.
- Side note: fabric-plus-comfort claims came back `insufficient` both times, so re-including them adds verifier calls
  but rarely support; watch whether they push L4 towards abstaining in the next dev_check.
- `make test`: 82 passed, 1 skipped (Windows-only launch-script test).

---

## 2026-11-05 · Numbers for the review-majority rule (`eval/majority_check.py`)

**Why:** team decision of 30 Oct (`docs/DECISIONS.md`): a clear majority of the reviews that mention a claim decides, a
real split gives "insufficient". The numbers are mine to set. Nothing in the pipeline changed yet.

**Method:** one model call per claim asks what EACH review says (support / contradict / none), then code applies every
rule to the saved answers. Kaggle, 5 Nov 2026, git `1990e43`, frozen data `1864cbd28f01c87d`. Two sets: the 200
ModCloth/RTR fit labels (165 support, 35 contradict) and the 92 claims of the official L4 dev run (68 questions, Charan's
`results/dev/L4/p2.jsonl`). 7 of 584 replies were unusable (counted as "none"). Saved answers are outside the repo.

Five reviews per claim:

| Rule | Fit: recall support / contradict | Fit: true fit called contradict | Fit: false fit called support | Fit: insufficient | L4: right action (of 68) | L4: wrong abstain |
|---|---|---|---|---|---|---|
| verifier today (one prompt) | 0.745 / 0.829 | 25 | 5 | 9.0% | 48 | 13 |
| any contradict decides, per-review answers | 0.291 / 0.943 | 115 | 1 | 1.5% | 43 | 20 |
| min 1 review, 60% | 0.745 / 0.800 | 20 | 3 | 13.0% | 52 | 10 |
| **min 2 reviews, 60%** | **0.733 / 0.657** | **17** | **2** | **18.5%** | **51** | **11** |
| min 2 reviews, two thirds | 0.655 / 0.543 | 13 | 0 | 30.0% | 50 | 12 |
| min 3 reviews, 60% | 0.697 / 0.486 | 13 | 2 | 26.5% | 50 | 12 |
| min 3 reviews, two thirds | 0.618 / 0.371 | 9 | 0 | 38.0% | 49 | 13 |

**Reading:**
- Proposed: **at least 2 reviews mention the claim and at least 60% of them agree; 5 reviews per claim.** Min 1 scores
  slightly higher (5 more contradict labels found of 35, 1 more right action of 68), but it lets a lone review decide,
  which is the problem the rule was meant to remove ("It provides lasting wear" contradicted by one review, 4 silent).
- Min 3 is too strict for 5 retrieved reviews: too few reviews mention a claim, so verdicts turn into "insufficient".
- 10 reviews per claim is worse for almost every rule, on both sets; stay at 5.
- 60% counts a 3-2 split as a majority. Two thirds would call it a split, at a clear cost in decided claims.

**Limits:**
- Against today's verifier the rule cuts both wrong kinds on the fit labels (25 → 17, 5 → 2), but finds fewer true
  contradictions (29 → 23 of 35) and says "insufficient" twice as often. Plain balanced accuracy falls from 0.787 to
  0.695. The labels are noisy and the contradict class is small, so this is a trade-off, not a clean win.
- The L4 column is recomputed from verdicts, not a re-run: same answers, no judge, no VSR. The real effect needs a rerun.
- Part of the L4 gain is not from the rule. Of the 4 fixed abstentions, c0083 is fixed by "a great fit for the shopper's
  request" being supported, an opinion the wider filter should remove. 2 questions get worse (c0013, c0132).
- Over-abstaining stays: 11 wrong abstentions remain, so the abstain policy question is still open.
- Trap a013 is now caught (1 review for, 4 against; today's verifier said support). Trap a015 still recommends: its fit
  claim is contradicted, but "lightweight and soft" is supported, and one supported claim is enough for `policy.py`.

## 2026-11-05 · v2.5 · review majority in code, shop facts in code, wider filter

**What failed:** see the majority check above and the L4 failure reading: one odd review decided claims; in 6 of the 13
flagged official L4 answers the only flagged claims were facts printed from the listing (c0077, c0124, c0136, c0143, a001,
a013); and 13 wrong abstentions, mostly on claims reviews cannot settle.

**What changed:**
- `verify.py`: VERIFY now asks what EACH review says (support / contradict / none). `majority_verdict` decides in code: at
  least 2 reviews mention the claim (`MIN_MENTIONS`) and at least 60% of them agree (`MAJORITY_SHARE`), else insufficient.
  Still one model call per claim. `confidence` is now the share of mentioning reviews that agree. Signature and first
  line kept. These numbers still need the team's OK.
- `score_claims.py`: JUDGE → v3. New `judge_claim`: `fact_from_listing` settles what plain code can (price, title, brand,
  colour, "not from X") with no model call; experience claims use the same majority rule; shop facts the code cannot
  settle and statements about reviews still go to the JUDGE prompt. `judge_agreement.py` calls the same function.
- `claim_kind`: request talk ("within the $22 budget", "the shopper's request", "preference", "worthwhile") is opinion;
  product features and offers (closure, pockets, sleeves, prints, patterns, colours, sale, discounts) are shop facts
  unless they name an experience; "fades", "peels", "cracks" count as experience.
- `llm.py`: MockLLM answers the new VERIFY format.
- Not changed: `policy.py` (P1). The abstain question is still open.

**Checked offline (no model; saved answers of the majority check and the official L4 scores):**
- All 20 verifier claims the wider filter drops were read by hand. They are request talk, shop facts or features; 8 had
  been `support` (for example "It has a drawstring closure."), so those answers lose a sentence.
- L4 recomputed (filter + majority, same answers): right action 48 → 57 of 68, wrong abstentions 13 → 5, recommend 47 → 54.
  **7 of the 9 newly recommended answers have no checked claim left**, so they say only title, brand and price. `policy.py`
  recommends when there are no claims. This is what lifts the number, and whether it counts as success is a team decision.
- Judge, official L4: code decided 112 claims. It agreed with the model on 99 and changed 13 from flagged to supported;
  all were read by hand and are correct against the title. It never turned a supported claim into a flagged one. Flagged
  answers 13 → 7 of 47 (only the code fact check; the majority rule on experience claims needs a run).
- L0 and L3 write free text, so their effect could not be recomputed offline; they need rescoring.
- `make test`: 135 passed, 1 skipped.

**Risks:**
- The judge and the verifier now share the review prompt and the rule (they still read different reviews: BM25 and dense).
  It is less independent than before, so L4's result needs the human labels even more.
- The filter patterns were again tuned on dev.
- Code facts can only make the judge kinder, which affects all configs, so every config must be rescored.
- Answer c0136 still says "They do pill over time" as a supported claim inside a recommendation.

### First real run (5 Nov 2026, dev_check L3 + L4, git `c46ca67`): a bug in my reader

**Bug:** the VERIFY replies came back in several shapes. About a quarter were not a JSON object (`[{"r1":"support"},...]`,
`["r1":"support",...]`), and `review_stances` read those as "no review mentions it". Example: "The fabric of the dress is
soft", 4 reviews support, saved as all none. So these numbers are **not** v2.5 as designed. Not seen in the majority check
(1% unusable): before that run I changed the prompt's `REVIEWS:` header to `EVIDENCE:`, and I did not re-test it.

**Fix:** stances are read from the reply text whatever its shape, and the tested `REVIEWS:` header is back. Tests cover the
four shapes.

Judge L3 and the verifier actions are from the run; "fixed reader" re-reads the saved replies. It is an estimate: the
answers are the run's, and 6 verifier claims would have been `support`, which would change those answers.

| Check | v2.4 official | run `c46ca67` | fixed reader (estimate) | rerun on the fix |
|---|---|---|---|---|
| L4 recommend / abstain | 47 / 21 | 53 / 15 | 54 / 14 | **54 / 14** |
| L4 right action (of 68) | 48 | 57 | 57 | **57** |
| L4 wrong abstentions | 13 | 5 | 5 | **5** |
| L3 answers with ≥1 flagged claim | 42/60 | 46/60 | 43/60 | **42/60** |
| L4 answers with ≥1 flagged claim | 13/47 | 18/53 | 16/53 | **16/54** |
| L3 VSR | 22/68 (32.4%) | 21/68 | 21/68 | **22/68 (32.4%)** |
| L4 VSR | 37/68 (54.4%) | 42/68 | 43/68 | **43/68 (63.2%)** |
| L4 recommendations with no checked claim | 11 | 22 | not re-read | **22** |
| Crashes | 0 | 0 | | **0** |

VSR here assumes every recommended L3/L4 product passes its constraints (100% in the official table); the same count
reproduces the official 22 and 37. L4 v2.4 → run `c46ca67`: 13 questions better, 8 worse, McNemar p = 0.38, so not a clear
gain yet. L3 is unchanged by the verifier: same action and product on 68/68.

**Still wrong after the fix (read by hand):**
- The judge still flags claims that restate the title of a bare answer, because they contain a size or fit word: "The
  sweater size is Small." (c0077, c0143), "The fit is loose." and "The size category is plus size." (c0100), "The skirt
  is large." (c0025). Review stances on these say nothing about the listing.
- c0100 "The material is linen and cotton.": 4 reviews say "not linen" against a listing that says linen. The judge marks
  it contradicted. That is the rule working, and a real conflict between listing and reviews; a shop-fact question for the
  team (PLAN section 6 settles facts by the listing).
- 22 of 53 recommendations have no checked claim, and 15 of the 42 VSR successes are among them. L4 v2.5 "succeeds" partly
  by saying less. Whether that should count is the open policy question.
- Trap a015 still recommends. a026 still abstains although its right action is recommend.

### Rerun on the fix (5 Nov 2026, dev_check L3 + L4, git `65b0f92`, frozen data)

All 254 stance replies were read in full, with no retries. L3 keeps the same action and product as the official run on
68/68. Development run, not official. Speed (L4, 100 calls): mean 1.44 s/call, 0 unreadable replies.

**Reading:**
- **Over-abstaining is much better:** right action 48 → 57 of 68, wrong abstentions 13 → 5.
- **VSR 37 → 43 of 68 is not a clear gain:** 15 questions better, 9 worse, McNemar p = 0.31. Against L3 the gain stays
  clear: 22 better, 1 worse, p < 0.001.
- **All of the net VSR gain comes from answers with no checked claim.** Successes with no checked claim: 7 → 15.
  All other successes: 30 → 28. L4 now recommends with no checked claim on 22 of 54 answers (was 11 of 47).
- **Answers with a flagged claim did not improve:** 28% → 30%. The fact check removes wrong flags, but the majority rule
  is stricter on experience claims, and these answers now keep other claims.
- **7 of the 16 flagged answers are title restatements** of an answer with no checked claim (c0025, c0043, c0052, c0077,
  c0081, c0100, c0143). The judge extracts them from the title, then checks them against reviews. Mostly a judge fault.
- **Verifier and judge can still disagree:** a002 "fits well" is supported on the verifier's reviews (dense) and split
  on the judge's (BM25). Same for p005 and c0140.
- **Remaining wrong actions (11):** 5 vague questions (L4 has no clarifying step), 5 wrong abstentions, trap a015.

---

## 2026-11-05 · aspects, taste, clarify, trade-off · first real-model check, then v1

**Data:** `eval/component_check.py` on dev only, Kaggle, git `bd6a7fb`, frozen data (log kept outside the repo). Code fixes
already in that run: `vague: "false"` read as true, empty question, style notes unknown to clarify, `occasion: "null"`
stored, injected reviews shown to aspects.

### What failed (v0, read one by one)

1. **Aspects were fake.** 36 of 38 listings returned exactly `fit -0.6 (4 mentions)`, the example in the prompt; the other
   2 were `fit +0.6 (4)`. Ratings ran from 3.3 to 4.9 with the same result. The coverage question (top 15 reviews against
   another 15) got the same copy on 14 of 15 listings, so it says nothing yet. L5 to L8 would have shown this to the
   selector, and trade-off notes repeated it ("a slightly better fit").
2. **Clarify over-asked.** It asked on all 5 vague questions, and wrongly on 11 of 63 others, all naming a product ("I want
   a shirt under $16", "Recommend a black dress below $1"). The right action there is not to ask.
3. **Taste missed occasions and dislikes.** Party was found, but "gym" and "everyday" went into likes with occasion null
   (3 of 8 shoppers). "nothing flashy" (p001) was lost. Style notes were always empty.
4. **Trade-off got the comparison backwards.** "gains a higher rating" at 3.8 against 4.2 (c0001); "gains ... a higher
   rating, but gives up ... a higher rating" (c0003, c0027, c0051); "lower price" at the same time as a "higher price
   point" for the cheaper item (c0025); "higher quality material" with nothing behind it (c0017, c0043). 2 of 20 had
   numbers not in the facts, and one of those, $3.15, was a correct subtraction.

### What changed

- `aspects.py` PROMPT v1: the model counts good and bad mentions per aspect, starting from `[0,0]`; code computes sentiment.
  A copied template now says nothing instead of something false.
- `taste.py`: `clarify_check` does not call the model when the message names a clothing type (`detect_categories`); the
  CLARIFY prompt is unchanged. UPDATE v1 defines occasion, handles "nothing X", and has an example from another product.
  Code also takes the occasion from a word left in likes (the word stays there, because `rerank_with_taste` reads likes).
- `tradeoff.py` v1: **no model call and no prompt.** Code writes the note from price, rating, rating count and aspects.
  `explain_tradeoff` keeps its signature (`llm` is now unused). The `[[TASK:tradeoff]]` prompt is gone, so this is a
  deliberate exception to "keep every prompt's first line", and needs the lead's OK.
- `score_claims.judge_run` leaves out the " Trade-off: " part: it is code-written and also about the other product, which
  the judge's listing does not show, so it would always fail.

**Checked offline:** 172 tests pass, 1 skipped. On dev: all 11 wrong asks are now stopped before the model; a015 ("Cardigans" is not in the category list) still
reaches the model, as it did in the run. **Aspects and taste v1 have not run on the real model yet.**

### Result after (5 Nov 2026, component check, git `094dbb8`, frozen data)

| Check | v0 | v1 |
|---|---|---|
| Aspects: different results on 38 listings | 2 | **37** (1 listing returned nothing) |
| Aspects: correlation of mean sentiment with star rating | not meaningful | **0.56** |
| Clarify: asked on vague (of 5) | 5 | **5** |
| Clarify: asked wrongly (of 63) | 11 | **0** |
| Taste: occasion found (of 8) | 5 | 5 from the model, **8 with the follow-up below** |
| Taste: "nothing flashy" kept in dislikes | no | **yes** |
| Trade-off: comparison backwards | many of 20 | **0** (written by code) |

**Aspects: is 15 reviews enough? (the brief's question)** Most-helpful 15 against another 15, on 15 listings with many
reviews: 97 aspects appear in both, mean gap 0.31 on the -1 to +1 scale (median 0.17), opposite sign on 10, gap of 1.0 or
more on 8. The overall picture is mostly stable, but one aspect of one product is not reliable: B000P50VWM style is -0.78
on the helpful reviews and +0.50 on the others. The model's counts are also rough, and some look too perfect (B0BDFCVJYF
is +1.0 on everything at a 3.5 star rating). Kept at 15, because more reviews means longer prompts; treat differences
under about 1.0 as noise.

**Follow-ups, code only, checked by tests, not re-run on the model:**
- Taste: the model still left "gym" and "everyday" out, and now also out of likes. The occasion is read from the message
  ("for the gym", "for everyday"). p001, p005 and p009 are covered by tests using their real first messages.
- Trade-off: with a 0.5 gap, notes listed up to 5 aspects, most of them within the noise above. Now a gap of 1.0 or more
  (exceeded by 8% of same-product pairs), at most 2 aspects.

**Not measured:** whether aspects, taste or clarify raise VSR or taste accuracy. That needs the L5 to L8 runs.

---

## 2026-11-05 · First full-system check on the real model (dev_check L6 + F-C, git `bf6f8ab`, frozen data)

**Why:** the components had only been tested one by one. L6 has aspects and taste with the verifier; F-C also has clarify and
trade-off. Development run, not official. L6 VSR assumes every product passes its constraints, because it runs the filter (the
same count reproduces the official L3 and L4). F-C has no filter, so its VSR needs the catalog and is not computed here.

**All parts work together:** 68/68 in both, 0 crashes. In F-C, clarify asked on 5 of 5 vague questions, and all 54
recommendations carry a trade-off note, none of it judged. Aspects: 443 distinct replies of 449, 6 all zero.

| | L4 v2.5 (65b0f92) | L6 (bf6f8ab) | F-C (bf6f8ab) |
|---|---|---|---|
| VSR | 43/68 | **32/68** | not computed |
| Right action (of 68) | 57 | 51 | 51 |
| Wrong abstentions | 5 | 10 | 8 |
| Answers with ≥1 flagged claim | 16/54 | 20/50 | 17/54 |
| Recommendations with no checked claim (successes) | 22 (15) | 13 (7) | 15 |
| Taste: liked product, all 8 | 0.625 | 0.625 | 0.375 |
| Model calls per question | 3.9 | 9.0 | 8.1 |
| Seconds per question | not compared | 19.3 | 17.9 |

**Reading:**
- **L6 is worse than L4 on this dev run:** 4 questions better, 15 worse, McNemar p = 0.019, not corrected for other comparisons.
  It did not raise taste accuracy either. Aspects and taste are real now, but nothing yet shows they help.
- **Cause not known.** L6 adds two parts at once, and L5 (the lead's run) is needed to separate them. Only 35 of the 48
  products match L4 where both recommend, so the parts do change the choice. Taste also runs on non-taste questions and
  reranks on "black pants".
- **Part of the drop is the metric:** L6 has fewer answers with no checked claim, and those succeeded 15 times in L4 and 7
  here. Other successes went 28 → 25. This is the same open question about answers with no checked claim.
- **Filter gaps on L6's wrong abstentions:** "It is a white skirt.", "It is a red satin dress." and "It is not from rocorose."
  are shop facts or request talk that reached the verifier (c0133, c0153).
- F-C's 8 wrong recommendations on impossible budgets are expected: F-C removes the constraint filter.

**Speed:** select_listing 3.94 s, extract_aspects 2.49 s (about 3,800 characters), verify_claim 0.88 s; 0 of 101 replies
unreadable in the L4 speed test. At about 19 s per question, a full config on test (171 questions) takes about 55 minutes.
