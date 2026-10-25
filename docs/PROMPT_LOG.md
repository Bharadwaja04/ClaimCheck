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

### Result after (to fill in from the re-run)

| Check | Before (v0) | After (v1) |
|---|---|---|
| "no logos or prints" (reviews silent) | contradict | |
| "minimal and black" (only "minimal" backed) | contradict | |
| "best fit for the shopper's request" | extracted → support | |
| opinion / review-statement / shop-fact claims extracted | 7 of 28 | |
| q01 claims extracted / checked | 10 / 6 | |
| "The t-shirt is durable." (must stay) | support | |
| q05 "thin and see-through" (must stay) | support | |
| Verdict counts (support / contradict / insufficient) | 18 / 5 / 5 | |
| Confidence values seen | 0.0, 0.8, 0.9 | |
| Actions correct (q01–q06) | 4 of 6 (q04 needs O; q05 data issue) | |
| Valid JSON | 44 / 44 | |

**Limit:** 6 practice queries only show whether the obvious failures are fixed. Real tuning follows on the frozen
dev data (task 4).
