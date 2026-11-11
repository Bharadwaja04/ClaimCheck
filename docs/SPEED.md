# Model speed and JSON reliability (P3, task 2)

**Measured 2026-10-24 on Kaggle**, 2x Tesla T4 (the run used one GPU), vLLM 0.32.0, `Qwen/Qwen2.5-7B-Instruct-AWQ`,
fp16, temperature 0, seed 0 (environment: `results/ENV.txt`). Command:

```
python -m claimcheck.llm --speed vllm --n 50
```

What it does: runs the real pipeline with the real v0 prompts (`[[TASK:...]]` templates in `pipeline.py`, `verify.py`,
`aspects.py`, `taste.py`, `tradeoff.py`) on the **dev** queries of `tests/fixtures` (6 queries), config `L4` then `L8`,
one call at a time, review retriever fixed to BM25 so only the model is timed. Every `generate()` call is timed and
every `generate_json()` reply is checked for valid JSON. Raw per-call log: `results/speed_raw.json`.

## Result

**61 calls: mean 1.00 s/call, median 0.76 s, min 0.23 s, max 2.91 s. JSON: 0 of 61 replies failed to parse
(first try), 0 after retry.** Well under the 5% threshold in the brief, so no prompt tightening is needed for JSON
validity. Model load: 71 s (weights and compile cache already on disk; a fresh session took 192 s on 23 Oct).

| task (prompt) | calls | mean s | median s | max s | mean prompt chars | mean output chars | JSON fails |
|---|---|---|---|---|---|---|---|
| tool_search | 10 | 0.41 | 0.42 | 0.52 | 290 | 54 | 0/10 |
| verify_claim | 10 | 0.41 | 0.41 | 0.46 | 555 | 38 | 0/10 |
| clarify_check | 6 | 0.60 | 0.41 | 1.02 | 556 | 58 | 0/6 |
| extract_aspects | 9 | 0.73 | 0.75 | 0.77 | 690 | 62 | 0/9 |
| taste_update | 7 | 1.34 | 1.40 | 1.69 | 522 | 129 | 0/7 |
| tradeoff | 3 | 1.55 | 1.64 | 1.72 | 474 | 204 | 0/3 |
| extract_claims | 8 | 1.77 | 1.53 | 2.91 | 519 | 272 | 0/8 |
| select_listing | 8 | 1.83 | 1.76 | 2.26 | 1351 | 236 | 0/8 |

| config | queries | LLM calls | calls/query | s/query |
|---|---|---|---|---|
| L4 | 6 | 19 | 3.2 | 3.2 |
| L8 | 6 | 42 | 7.0 | 7.0 |

**Reading:** call time follows the length of the *reply*, not the prompt. Short-verdict tasks (`tool_search`,
`verify_claim`) take ~0.4 s; tasks that write prose (`select_listing`, `extract_claims`, `tradeoff`) take 1.5–1.8 s.

## Re-measured on real dev data (27 Oct 2026, unfrozen Charan dataset, L4, 104 calls)

**Mean 1.14 s/call (median 0.63 s, max 4.28 s).** `select_listing` is the slowest: 3.61 s on 5,154-character prompts
(1.83 s on the fixtures). `verify_claim` 0.61 s, `extract_claims` 0.94 s, `tool_search` 0.38 s. L4: 5.7 s per question.
JSON: 0 of 104 replies unreadable; 8 (7.7%) needed the missing `}` added (all EXTRACT). Model load 74 s.
The extrapolation below still holds: 1.14 s/call × ~42,000 calls ≈ 13 GPU-hours.

## Re-measured on the frozen data (28 Oct 2026, `1864cbd28f01c87d`, git `213f3e1`, L4, 102 calls)

**Mean 1.46 s/call (median 0.67 s, max 5.24 s).** `select_listing` 4.16 s on prompts of ~5,650 characters, `extract_claims`
1.05 s, `verify_claim` 0.60 s, `tool_search` 0.39 s. L4: 6.5 s per question (23 questions). JSON: 0 of 102 replies
unreadable; 11 (10.8%) needed the missing `}` added (all EXTRACT). Model load 77 s.
At 1.46 s/call × ~42,000 calls ≈ 17 GPU-hours: still within the Kaggle budget, with less spare room than before.

## Re-measured on verifier v2.5 (5 Nov 2026, frozen data, git `65b0f92`, L4, 100 calls)

**Mean 1.44 s/call, 0 unreadable replies.** v2.5 keeps one model call per claim, so the study estimate does not change.

## Does the study fit? (extrapolation, PLAN section 8)

`GPU time = calls/query x queries x s/call`

- PLAN section 8 estimates the whole grid at about 200 call-units x ~210 queries ≈ 42,000 calls, plus claim scoring.
- At the measured 1.0 s/call that is **~12 GPU-hours**; at a pessimistic 3x slowdown for real data (see caveats)
  **~35 GPU-hours**, split over three Kaggle accounts ≈ 12 h each. The PLAN assumed 4–5 s/call (~50+ GPU-hours),
  so the measured speed is about 4x better than planned.
- Calls per query on fixtures (L4 3.2, L8 7.0) are below the PLAN's guesses (L4 ~9, L8 ~17) because fixture answers
  contain few claims; the extrapolation above keeps the PLAN's higher call counts.
- **Conclusion: on these numbers the study fits without concurrency.** Concurrency (vLLM batching, a P1 task) remains
  the fallback if real-data numbers come out much slower.

## Caveats (re-measure when real data lands)

1. **Fixture data, not real data.** 6 tiny made-up dev queries with short reviews. Real Amazon reviews make
   `select_listing` and `verify_claim` prompts longer; prompt length matters less than reply length here, but this
   must be re-measured on real dev data: `python -m claimcheck.llm --speed vllm --n 100 --data-dir data/processed`.
2. **Sequential, single GPU.** The harness sends one call at a time; vLLM can batch many requests, so this is a
   worst case for throughput.
3. **v0 prompts.** Prompt changes during tuning (tasks 3–4) can change reply length and therefore speed.
4. **Quality not measured here.** Valid JSON is not a correct answer: in the 23 Oct smoke test `clarify_check` called
   "hi" not vague and a fully specified request vague. Correctness is tasks 3–4.
5. **JSON count used the old definition.** On 24 Oct a reply counted as valid JSON if anything parsed, including a
   bare list. Since 25 Oct `generate_json` only counts an object as valid and flags replies that needed a closing
   bracket added. The 24 Oct traces of the same v0 prompts show complete objects in every reply, so the 0% should
   hold, but the re-measure on real data uses the stricter count.
6. Kaggle GPU quota per account (commonly ~30 h/week) was not checked in this run; each owner should confirm theirs.
