# ClaimCheck architecture: how the pieces fit

Written for the integrator (P1). Read this before merging anything from P2 or P3.

## The one-minute picture

```
 data_scripts/ (P2)            src/claimcheck/ (shared)                      results/ + eval/
 ───────────────────           ─────────────────────────                    ─────────────────
 01 inspect schema             Catalog (listings, reviews)  ◄── data/processed/*.jsonl
 02 build catalog   ──────────►  │
 03 fit labels                   ▼
 04 queries         ──────────► run_query(query, Flags, Deps)  ──► RunLog ──► results/<config>/<owner>.jsonl
 05 adversarial                  │  uses LLMClient (P3)                          │
 06 personas                     │  uses retrievers (dense | bm25)               ▼
 07 freeze (FROZEN.json hash)    ▼                                      eval/score_claims, judge_agreement
                           decide_action (policy.py)                    eval/aggregate  ──► tables, McNemar + Holm
```

Rule of the whole project: **one pipeline, many configs.** A config is only a `Flags` object, so ablations never fork code.

## The pipeline, step by step (`pipeline.py::_run`)

1. **Conversation loop.** Flag **M** updates a taste profile from each user turn. Flag **O** asks `clarify_check`: is the request too vague? If vague and the scripted user has another turn, we "ask" and append their answer. If still vague at the end, action = `clarify` and we stop.
2. **Constraints.** Always parsed into a `ConstraintSet` (price, colour, material, brand, category). Only *enforced* with flag **C**.
3. **Candidate pool.** Flag **T** lets the LLM rewrite the query. With **C**, listings failing the constraints are filtered out first. The retriever returns `POOL_K=20`; flag **M** reranks by taste; the top `SHOW_K=8` go to the selector. If C is on and nothing passes: abstain.
4. **Evidence.** Flag **R** retrieves `EVIDENCE_K=3` review passages per shown listing (injection-looking text dropped). Flag **A** adds per-aspect sentiment summaries (cached).
5. **Selection.** One LLM call picks a `listing_id` and writes an answer. The id must be one of the shown ones, otherwise there is no selection.
6. **Verification (V).** Claims are extracted from the answer, each is checked against review evidence (support / contradict / unknown). The final answer is rebuilt from only the *supported* claims.
7. **Trade-off (X).** One sentence comparing the pick with the runner-up.
8. **Policy (`policy.py`).** Deterministic: clarify > abstain > recommend. Not an LLM decision, so action correctness is measurable.

Everything is written to a `RunLog` (candidates, constraints parsed, claims, verdicts, action, final text). Scoring never re-runs the model; it reads logs.

## What each track owns (contracts)

| Track | Owns | Others rely on |
|---|---|---|
| **P1 Bharadwaj** | `pipeline.py`, `policy.py`, `eval/`, PLAN/docs, CI, `progress.py`, `assign.py` | everyone calls `run_query` / `Flags` |
| **P2 Charan** | `data_scripts/`, `data/processed/`, `FROZEN.json`, labels, `schemas.py` field meanings | `Catalog` loads `listings.jsonl` / `reviews.jsonl`; `Listing`/`ReviewPassage`/`Query` shapes |
| **P3 Narsing** | `llm.py`, `results/ENV.txt`, speed docs, prompts log, dense retriever, review retrieval | `LLMClient.generate / generate_json`, `[[TASK:...]]` prompt tags, `retrieve(listing_id, text, k)` |

Interfaces that must not change silently: `Listing`, `ReviewPassage`, `Query`, `RunLog` fields (schemas.py); `LLMClient.generate_json`; `Retriever.retrieve`; the `[[TASK:name]]` prefix in prompts (the mock LLM and tests key off it).

## What P2 and P3 have done so far

**P2 (Charan), `p2/work`.** Docs only: `docs/SCHEMA_NOTES.md`. He loaded the real Amazon Reviews 2023 files and confirmed the field names match what `02_build_catalog.py` expects. The important finding: price is present for only ~10% of items (below our 15% bar), and `Amazon_Fashion` yields only 920 (min 10 reviews) or 1,650 (min 5 reviews) usable listings, against a 3,000–5,000 target. He proposes switching to `Clothing_Shoes_and_Jewelry`. No code changed.

**P3 (Narsing), `p3/work`.** `llm.py` (+173 lines): per-call timing and a call log, `CLAIMCHECK_TRACE` env var for debugging, hardened `VLLMClient` / `TransformersClient`, and `smoke()` / `speed()` helpers. Also `results/ENV.txt` (environment freeze), `docs/SPEED.md` and `results/speed_raw.json` (about 1 s per call, so the compute plan is comfortable). The interface other code uses is unchanged, so the pipeline needs no edits.

**Trial merge of both into `p1/work`:** no conflicts, 63 tests pass.

## Merge checklist (do this each time a PR arrives)

1. `git fetch --all --prune`, then `make progress REMOTE=1 BRANCHES=1` to see who did what and whether milestones hold.
2. `git log --oneline origin/main..origin/pN/work` and `git diff --stat origin/main...origin/pN/work`: does the PR touch only that person's files? (CODEOWNERS enforces review.)
3. Merge `origin/main` into the branch first (or ask them to), then run `make test`. Schema or `llm.py` changes get extra scrutiny.
4. Data PRs: check that `FROZEN.json` hash matches the files, and that nothing under `data/processed` changed after the freeze date.
5. Result PRs: one file per owner per config; `aggregate` warns on mixed environments (different `ENV.txt`), which would make configs not comparable.
6. Merge only through a PR into `main`, never by pushing.

## Known risks (as of 24 Oct)

- **Catalog size** (above). Decision needed from P1 before the 27 Oct freeze.
- **`clarify_check`** misclassifies on some inputs (Narsing's note). It drives the O flag and action correctness, so it needs a prompt pass once real data exists.
- **Real-data quality is unmeasured.** Constraint parser, dense retriever and judge agreement have only run on the mock/sample data so far.
- **`ENV.txt`** is a whole Kaggle image freeze; the few pins that matter (vllm, transformers, torch, model revision) should also sit in `requirements-run.txt`.
- **CI** has not yet been seen green on GitHub.
