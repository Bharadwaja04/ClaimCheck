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
4. **Too many claims.** q01: 10 claims extracted, `extract_claims` keeps the first 6, so 4 were never checked
   (including "can be dressed up or down", which a review supports).
5. **Confidence carries no information.** Every verdict was 0.8 (0.9 once), or 0.0 for insufficient.

Baseline counts (L4, 28 verified claims): support 18 · contradict 5 · insufficient 5.
Of the 5 contradicts, 3 are wrong (problem 1) and 2 were verdicts on opinions. 7 of the 28 claims were opinions,
statements about reviews, or shop facts that reviews cannot check.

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
| opinion / review-statement / shop-fact claims extracted | 7 of 28 | **1 of 14** ("fits the shopper's request perfectly" → insufficient, dropped) |
| q01 claims extracted / checked | 10 / 6 | 3 / 3 |
| "The t-shirt is durable." (must stay) | support | **support** (0.9) |
| q05 "thin and see-through" (must stay) | support | **support** (0.9) |
| Verdict counts (support / contradict / insufficient) | 18 / 5 / 5 | 10 / 1 / 3 |
| Confidence values seen | 0.0, 0.8, 0.9 | 0.0, 0.6, 0.9 (now varies) |
| Actions correct (q01–q06) | 4 of 6 | 4 of 6 (unchanged; same products chosen) |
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

### Result after (to fill in from the re-run)

| Check | v1 | v2 |
|---|---|---|
| Claims not stated in the answer ("runs true to size" in q02/q05) | 2 | |
| q01 "no logo" / "dressed up or down" extracted | no / no | |
| Opinion / review-statement / shop-fact claims | 1 of 14 | |
| Wrong "contradict" verdicts | 0 | |
| "durable" (q01) and "thin and see-through" (q05) still support | yes / yes | |
| Verdict counts (support / contradict / insufficient) | 10 / 1 / 3 | |
| Chatter after JSON in EXTRACT replies | 1 | |
| Actions correct (q01–q06) | 4 of 6 | |
| Valid JSON | 30 / 30 | |

Because answers can differ between sessions (v1 problem 4), compare claims against the answer text of the same run,
not against the earlier run's answer.

**Limit:** 6 practice queries only show whether the obvious failures are fixed. Real tuning follows on the frozen
dev data (task 4).
