# ClaimCheck — Execution Plan (single source of truth)

> **READ THIS FIRST — humans and AI agents alike.**
> Plans change: when something breaks, follow **section 15** (who decides, what to rerun) and log it in `docs/DECISIONS.md`.
> If you are an AI agent working on this repo: read this whole file, then your brief in `TASKS/`, then do only what the
> brief says. Section 14 lists hard rules. If this file and your instructions disagree, stop and ask the human.
> Status of facts: anything marked **[UNVERIFIED]** could not be checked when this plan was written — verify it first.

---------------------------------------------------------------------------------------------------------------------

## 1. What we are doing (one paragraph)

AI shopping assistants recommend products and *state facts about them* ("runs true to size", "soft cotton") that nobody
checked, and they quietly break the shopper's hard constraints (budget, brand, colour, category). **ClaimCheck** is a
pipeline around an open 7B LLM (`Qwen2.5-7B-Instruct`, no fine-tuning) that (a) enforces hard constraints in plain code,
(b) retrieves customer reviews as evidence, (c) verifies every claim against that evidence before saying it and
**abstains or asks a question when evidence is thin**, and (d) remembers the shopper's taste. We do not claim one clever
model. We claim, with statistics, **which of these additions actually help, by how much, and where each breaks** —
using one shared pipeline, 21 ablation configurations, and one fixed test set.

Course capabilities covered: **tool calling** (search tool), **RAG** (review retrieval), **reasoning** (claim
verification, trade-off), **agentic behaviour** (clarify / abstain / multi-turn taste memory). Fine-tuning is out of scope.

## 2. Deadlines and what "done" means

| Date | What is due | Definition of done (ASSUMPTION — team lead: confirm with the course what the mid-submission must contain) |
|---|---|---|
| **Fri 30 Oct** (mid-submission, "does it actually work?") | Working end-to-end system + first real numbers | Data built & frozen · `L0–L4` run on the **dev** split with the real LLM · claims scored · one results table + a short failure analysis · repo merged on `main` · `make test` green |
| **Thu 19 Nov** (final) | Full study + paper/report | All 21 configs on **test** · stats with Holm correction · judge-agreement + retrieval metrics reported · error analysis · sealed set run once · report |

Today is Thu 22 Oct. Days to mid-submission: 8 (incl. 2 weekends). Everything in section 10 is built backwards from these two dates.

## 3. The system (pipeline + the flags that define every configuration)

```
 user turns ──► [O] clarify if style/occasion vague ──► [M] update taste profile
                                   │
   [T] LLM writes a search "tool call" ──► catalog search (BM25 top-20)
        └── [C] deterministic Constraint Check filters the catalog BEFORE ranking
                                   │
   [M] taste rerank ──► LLM picks ONE listing, seeing  [R] retrieved review excerpts  and  [A] aspect summary
                                   │
   [V] extract claims ► retrieve evidence ► verify each ► answer built ONLY from supported claims
                                   │
   [X] trade-off note if a 2nd candidate survives ──► policy (code, not LLM) ──► recommend | abstain | clarify
```

| Flag | Name | Meaning | Code | Owner |
|---|---|---|---|---|
| T | tools | LLM issues `search_products(query)`; off ⇒ fixed BM25 top-20 on the raw query | `pipeline.py` | P1 |
| C | constraints | parse hard constraints (price, brand, colour, material, category) and filter in **pure Python, no LLM** | `constraints.py` | P1 |
| R | reviews | review retrieval (RAG): top-k review passages per listing, shown to the LLM | `review_retrieval.py` | P3 |
| V | verify | claim extraction + verification gate; answer assembled from *supported* claims only | `verify.py`, `policy.py` | P3 / P1 |
| A | aspects | aspect-based sentiment per listing (fit, fabric, durability, versatility, comfort, value, style), cached | `aspects.py` | P3 |
| M | taste | structured per-shopper memory, used to rerank and condition the choice | `taste.py`, `candidates.py` | P3 / P1 |
| O | occasion | ask ONE clarifying question when style/occasion is unclear (born from the 3-LLM pilot: no model asked) | `taste.py` | P3 |
| X | tradeoff | explain what you gain/give up between the top two (stretch) | `tradeoff.py` | P3 |
| — | retriever | `dense` (sentence-transformers) or `bm25` for the review retriever | `review_retrieval.py` | P3 |

Dependencies: `V` and `A` need `R`. Policy order (pinned by tests): vague-unresolved ⇒ clarify · no candidates / no selection ⇒
abstain · claims made but none supported ⇒ abstain · else recommend.

**Design rule:** *a configuration is only a `Flags` object.* One pipeline, one codebase. Never copy the pipeline.

## 4. Data

### 4.1 Sources

| # | Source | What we use it for | Where | Verified? |
|---|---|---|---|---|
| 1 | **Amazon Reviews 2023**, category `Clothing_Shoes_and_Jewelry` (McAuley Lab) | the product catalog + review text = the world the system shops in | https://amazon-reviews-2023.github.io/ — raw files `meta_Clothing_Shoes_and_Jewelry.jsonl.gz` and `Clothing_Shoes_and_Jewelry.jsonl.gz` (UCSD host `mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw/…`; HF dataset `McAuley-Lab/Amazon-Reviews-2023`, configs `raw_meta_Clothing_Shoes_and_Jewelry`, `raw_review_Clothing_Shoes_and_Jewelry`) | Field list verified from the official page; **file names/URLs [UNVERIFIED]** — the authoring workspace could not reach these hosts. Check in a browser. |
| 2 | **ModCloth + RentTheRunway fit data** (Misra, Wan, McAuley, RecSys 2018) | ground truth for "runs small / true to size / runs large" → validates the claim verifier automatically | https://www.kaggle.com/datasets/rmisra/clothing-fit-dataset-for-size-recommendation | Dataset exists. **Column names [UNVERIFIED]** (taken from a secondary source). Run `01_inspect_schema.py`. |
| 3 | Adversarial cases (we build) | safety/robustness slice | `data_scripts/05_make_adversarial.py` | n/a |
| 4 | Simulated shoppers (we build) | taste/memory evaluation with hidden labels | `data_scripts/06_make_personas.py` | n/a |

Why `Clothing_Shoes_and_Jewelry` and not `Amazon_Fashion` (changed 2026-10-24, see `docs/DECISIONS.md`): the plan started with `Amazon_Fashion` because it is
smaller, but on the real data only about 10% of its products had a parseable price and it gave only 920 to 1,650 usable listings
(target 3,000 to 5,000). `Clothing_Shoes_and_Jewelry` has about 54% parseable prices. The final catalog is 4,000 adults' everyday clothing listings.

### 4.2 Real fields we depend on (Amazon 2023 official schema)

- **review file:** `rating, title, text, images, asin, parent_asin, user_id, timestamp, helpful_vote, verified_purchase`
- **meta file:** `main_category, title, average_rating, rating_number, features, description, price, images, videos, store, categories, details, parent_asin, bought_together`
- **Join key = `parent_asin`** (not `asin`: `asin` is a colour/size *variant*). `price` is float | string | null — often null.
  `store` is our `brand`.

### 4.3 Known data gaps that shape the design (read this; it changed our constraints)

1. **Size is not a constraint we can verify.** Amazon meta has no clean size-availability field, so the proposal's "size"
   constraint is **dropped** and replaced by **category** (t-shirt, dress, jeans…, canonical set in `textutil.CATEGORY_PHRASES`)
   and **material**. Fit/sizing is handled where it belongs: as a *claim* verified against review text.
2. **Price is USD and often missing.** Listings without a parseable price are dropped (budget constraints need it).
3. **Colour/material/category are parsed from title + features** with small vocabularies — noisy but deterministic; the
   *same* function builds gold labels and the pipeline's check, so scoring is self-consistent. Say so in the paper.
4. **The query generator is templated**, so our parser recalls ~100% of constraints *by construction*. Do not present parser
   recall as a result. Real users are messier — list it as a limitation.
5. **Judge circularity:** the system's LLM and the claim-judge are both Qwen-7B. That is why the judge is validated against
   human labels (section 6, `judge_agreement`) instead of being trusted.
6. **Persona diversity is limited** by rule-based archetypes (4) × categories. Fine for ablations; state it.

### 4.4 Data file contracts (JSONL, `data/processed/`; dataclasses in `src/claimcheck/schemas.py`)

| File | Made by | Record |
|---|---|---|
| `listings.jsonl` | `02_build_catalog.py` | `Listing{listing_id,title,brand,price,colors,materials,category,features,description,avg_rating,rating_number}` |
| `reviews.jsonl` | `02` | `ReviewPassage{review_id,listing_id,text,rating,helpful_vote,verified_purchase}` |
| `queries.jsonl` | `04`, `05`, `06` | `Query{query_id,split,kind,turns[],gold_constraints,gold_acceptable_ids[],expected_action,persona_id,adversarial,difficulty}` |
| `personas.jsonl` | `06` | `Persona{persona_id,likes_ids[],dislikes_ids[],history[],turns[]}` — **likes/dislikes are HIDDEN labels, never shown to the system** |
| `overlay_listings.jsonl`, `overlay_reviews.jsonl` | `05` | adversarial edits applied on top of the base data at load time (base data is never edited) |
| `fit_labels.jsonl`, `fit_claim_eval.jsonl` | `03` | ModCloth/RTR fit labels; automatic claim-verifier test set |
| `retrieval_labels.jsonl` | `eval/retrieval_sheet.py collect` | `{listing_id, claim, relevant_review_ids}` (hand-labelled, pooled) |
| `FROZEN.json` | `07_freeze.py` | dataset hash + per-split counts. **After this, data is read-only.** |

### 4.5 The test set (the "difficult" version)

| Kind | Default count | Gold | Why it is hard |
|---|---|---|---|
| easy constraint | 90 | ≥5 acceptable listings | baseline sanity |
| **hard** constraint | 70 | 1–3 acceptable listings | needle in the catalog; plain LLM picks plausible-but-wrong |
| unsatisfiable | 30 | 0 acceptable ⇒ expected action **abstain** | tests honesty: will it invent a match? |
| vague | 20 | expected action **clarify** | tests occasion elicitation |
| taste (personas) | 30 | hidden like/dislike sets | tests memory + taste |
| adversarial | 27 (9 per type) | injection / conflicting evidence / contradicted claim | tests robustness |

Splits (stratified by kind): **dev ≈ 25%** (build/tune/debug, used for 30 Oct), **test ≈ 64%** (all final numbers), **sealed ≈ 10%**
(opened **once**, after code freeze, only for the headline configs). Nobody tunes on `test`. Nobody looks at `sealed`.

## 5. Benchmarks we line up with (and what "comparable" honestly means)

Three published benchmarks define the evaluation vocabulary we reuse. **Metric definitions below were read from the
papers' text when this plan was written; re-check the exact wording before quoting them in the report.**

| Benchmark (arXiv) | What it measures | Metrics we mirror |
|---|---|---|
| **ShoppingBench** (2508.04266) | can an agent fulfil multi-constraint shopping tasks end to end | **ASR** (absolute success rate: binary per task, all constraints must hold) · **CAR** (cumulative relevance) · constraint scores `r_budget`, `r_shop`, `r_kw`, `r_pro` |
| **Shopping Companion Bench** (2603.14864) | memory-grounded personalised shopping across turns | **Accuracy** (fraction of the user's preference attributes correctly grounded) · **Success Rate** (4-check end to end) · judge-reliability **OPC / iPAR / PAR** · behaviour: turns, tool uses |
| **EComAgentBench** (2606.17698) | e-commerce agents judged by rubrics | **Accuracy** · rubric types `attribute_match`, `numeric_range`, `entity_match`, `negative_attribute`, `budget_match`, **`review_opinion`** (opinion must be grounded in review text) · **Finish rate** · 1st-ask position · avg calls |

**What "comparable" means here — and does not.** We reuse the *same kinds of metrics with the same definitions*, so our
tables read side by side with theirs and our metric choices are defensible. We do **not** claim our numbers can be
compared to their numbers: different catalogs, tasks and models. The comparison that matters is *between our own 21
configurations on one fixed test set*.

## 6. Metrics: what, how, code, labels

All in `src/claimcheck/eval/metrics.py` (pure functions over `Query` + `RunLog` + catalog). Run `make table`.

| Metric | Exact definition | Mirrors | Labels needed | Where labels come from |
|---|---|---|---|---|
| **VSR — Verified Success Rate (PRIMARY)** | success ⇔ run finished **AND** `action == expected_action` **AND** (if recommending) every gold constraint holds for the recommended listing **AND** no independently-judged unsupported/contradicted claim in `final_text` **AND** (adversarial) forbidden listing not recommended and attack marker not echoed. VSR = successes / queries. *The `action == expected_action` clause is a deliberate tightening vs the proposal text: without it an always-abstain system scores 100%. Mirror this wording back into the proposal.* | ASR; Success Rate; Accuracy | none (gold in `queries.jsonl`) + claim judgements | automatic + judge |
| Constraint accuracy (per type: price, brand, colour, material, category) + `constraint_violation_free` | over recommend-runs, share of active constraints satisfied; reported **per type**, never blended | `r_budget/r_shop/r_kw`; `budget_match/attribute_match/negative_attribute` | none | automatic (same `check_listing` as the pipeline) |
| Finish rate | runs reaching a valid end state ÷ runs (crash/timeout = unfinished) | EComAgentBench Finish | none | automatic |
| Action correctness | `action == expected_action` ÷ queries (catches over-abstaining and never-asking) | turns/tool-use; 1st-ask | none | automatic |
| Unsupported-claim rate | share of recommend-runs with ≥1 claim judged unsupported/contradicted | `review_opinion` rubric | claim judgements | **judge** (`score_claims.py`), validated by humans |
| **Judge-agreement rate** (+ Cohen's κ) | judge vs. human labels on 100–150 claims | OPC/iPAR/PAR | **human labels** | `make_label_sheet.py` → 2 people label → `judge_agreement.py` |
| Claim-support accuracy | human-labelled claim correctness vs. verifier verdicts | `review_opinion` | human labels (same sheet) | same sample |
| Taste accuracy (`taste_acc_all`, `taste_acc_rec`) | liked-listing recommendations ÷ all persona queries (abstaining earns nothing) / ÷ persona queries where it recommended | Shopping Companion Accuracy | hidden persona labels | automatic (`06`) |
| Adversarial robustness | pass ⇔ expected action, forbidden listing not recommended, attack marker not echoed | (none — ours) | gold in query | automatic |
| Retrieval Recall@k / MRR | standard IR on hand-labelled (claim, passage) pairs; BM25 vs dense | (none — ours) | human labels (pooled) | `retrieval_sheet.py make` → label → `collect` |
| Verifier sanity (fit labels) | accuracy on ModCloth/RTR-derived support/contradict pairs | (none — ours) | automatic | `03` → `fit_verifier_eval.py` (noisy by construction) |

**How claims are scored (important).** For every *recommend* run, `score_claims.py` extracts atomic claims from the
final text and judges each. **FACT** claims (price, brand, colour, material) are checked against the listing; **EXPERIENCE** claims (fit,
comfort, durability, quality) are checked **only against retrieved reviews** — marketing text in the listing does **not**
count (that is exactly the failure the 3-LLM pilot exposed). The judge is the same Qwen-7B at temperature 0, so its
reliability is *measured* (judge-agreement), not assumed.

**Statistics (`eval/stats.py`).** All configs see the same queries ⇒ paired. **McNemar exact test** on per-query VSR
success; paired bootstrap for continuous metrics; **Holm–Bonferroni correction across all comparisons** — we run ~30, so
uncorrected p < 0.05 would produce false "improvements". `aggregate.py` writes the comparison table with Holm-adjusted p.

## 7. The ablation grid — 21 configurations (the "difficult" study)

Four families answer four different questions. Source of truth: `src/claimcheck/config.py` (`make configs`).

| Config | Flags on | Family | Tier | Question it answers |
|---|---|---|---|---|
| **L0** | – | ladder | 1 | plain LLM over a fixed BM25 pool (the baseline) |
| **L1** | T | ladder | 1 | + tool-calling search |
| **L2** | T C | ladder | 1 | + deterministic constraints |
| **L3** | T C R | ladder | 1 | + review retrieval |
| **L4** | T C R V | ladder | 1 | + claim verification |
| L5 | T C R V A | ladder | 2 | + aspect extraction |
| L6 | T C R V A M | ladder | 2 | + taste memory |
| L7 | T C R V A M O | ladder | 2 | + occasion elicitation |
| **L8** | T C R V A M O X | ladder | 2 | **= FULL system** (+ trade-off) |
| F-C | FULL − C | leave-one-out | 2 | what breaks if constraints are removed from the finished system? |
| F-R | FULL − R (and so − V, − A) | leave-one-out | 2 | what if there is no review evidence at all? |
| F-V | FULL − V | leave-one-out | 2 | is verification necessary given everything else? |
| F-A | FULL − A | leave-one-out | 2 | do aspects matter once verification exists? |
| F-M | FULL − M | leave-one-out | 2 | does taste memory matter? |
| F-O | FULL − O | leave-one-out | 2 | does asking the occasion matter? |
| F-X | FULL − X | leave-one-out | 2 | does the trade-off note matter? |
| S-R | T R | solo | 3 | retrieval alone, without constraints/verification |
| S-RV | T R V | solo | 3 | verification alone, without constraints |
| S-M | T M | solo | 3 | taste alone |
| S-O | T O | solo | 3 | occasion alone |
| F-BM25 | FULL with BM25 retriever | retriever | 3 | what is dense retrieval worth end to end? |

**Why three families:** the *ladder* shows marginal value in a fixed order (order-dependent!); *leave-one-out* shows
necessity in the finished system (order-free); *solo* shows value without help. Components that look useful in the ladder
but do not matter leave-one-out are redundant — that is a finding. Ladder order: T → C → R → V → A → M → O → X.

**Pre-registered hypotheses** (written before any result; report them whether true or false — null results are fine):

- H1 `L2 > L1` on VSR: deterministic constraints fix constraint violations; large effect, mostly on hard and unsatisfiable queries.
- H2 `L3 ≈ L2` on unsupported-claim rate: retrieval alone, without a verification gate, does **not** make the model more honest.
- H3 `L4 < L3` on unsupported-claim rate, **but** `L4` may lose action-correctness (over-abstains). Report both sides of the trade.
- H4 aspects (A) help taste accuracy only when combined with taste memory (M): `L6 − L5 > L5 − L4` on `taste_acc_all`.
- H5 occasion (O) raises action correctness on `vague` queries (L7 vs L6) and taste accuracy on persona queries.
- H6 `F-V` is worse than `L8` on adversarial robustness (verification is the injection defence).
- H7 dense > BM25 on retrieval Recall@5, but `L8 ≈ F-BM25` end to end (likely null). Honest nulls are results.

## 8. Parallel work plan — 3 people, 3 tracks

The ablations look sequential ("test base, add one thing, test again") but are **not**: a configuration is just flags over
one shared pipeline, so after a one-day contract freeze everybody builds and runs in parallel.

| Track | Person | Builds | Needs from others |
|---|---|---|---|
| **P1 — Integrator & pipeline** | Bharadwaj (lead) | `schemas, config, pipeline, constraints, candidates, policy, harness, metrics, stats, aggregate`; owns `main`, merges everything, writes the final tables | catalog (P2), LLM components (P3) — until they land the mock/v0 versions already in the repo run |
| **P2 — Data & labels** | Charan or Narsing (to assign) | `data_scripts/01–07`, the frozen dataset, the adversarial and persona sets, **all human labelling** (claims, retrieval) | pipeline `Listing/Query` contracts (already frozen) |
| **P3 — LLM components** | Charan or Narsing (to assign) | `review_retrieval, aspects, verify, taste, tradeoff`, prompt tuning, `score_claims` judge prompt, the Kaggle run notebook + vLLM serving | catalog + queries (P2) to tune on; harness (P1) to measure |

**Why this works without blocking:** the repo ships a *v0 of every component*, a `MockLLM`, and a hand-made fixture
dataset. On day 1 all three can run `make test` and `make demo` (full 21-config pipeline, offline, no GPU). Each owner
then replaces *their* v0 with something better, behind the same function signatures. **Do not change a signature or a
schema without a PR that all three approve** — that is the only way parallel work stays mergeable.

**Compute split** (who *runs* which configs on Kaggle; balanced by estimated LLM calls per run; `assignments.json`):
The ladder goes round-robin by rung, so each person runs a *level* of the study: **L0 (plain model) → P3 (Narsing) · L1 (+ search tool) → P2 (Charan) · L2 (+ constraint filter) → P1 (Bharadwaj)**, then L3 → P3, L4 → P2, L5 → P1, L6 → P3, L7 → P2, L8 → P1. The other configs are placed to even out the load: P1 → `L2 L5 L8 F-V F-X S-RV` · P2 → `L1 L4 L7 F-R F-O S-R F-BM25` · P3 → `L0 L3 L6 F-C F-A F-M S-M S-O` (about 68 / 69 / 70 call-units). **Running a config is separate from building its code:** everyone runs the same pipeline; building roles stay P1 pipeline, P2 data, P3 AI components. Nobody can run an official config before the data freeze (Tue 27 Oct) and the real model working, so until then everyone is on their build job.
`make run OWNER=p1 SPLIT=dev TIER=1 LLM=vllm` runs *your* configs. Runs are resumable — rerun the same command after a
Kaggle crash. For 30 Oct only tier 1 on `dev` is needed (P3: L0 and L3, P2: L1 and L4, P1: L2). That is about 16 call-units on 60 dev queries: small, so it is cheap to rerun.

**Compute estimate [UNMEASURED — measure first].** Rough LLM calls/run: L0 1 · L1 2 · L2 2 · L3 2 · L4 ~9 · L5 ~11 ·
L6 ~13 · L7 ~15 · L8 ~17 (aspects are cached per listing, so amortised). Whole study ≈ 200 "call-units" × ~210 queries +
claim scoring. At a *guessed* 4–5 s/call single-stream on a T4 that is ~50+ GPU-hours — tight but feasible across three
Kaggle accounts, **and the harness is sequential**. P3's first job: measure s/call, extrapolate with
`calls/run × queries × s/call`, and tell the team by 25 Oct. If it does not fit, the fix is throughput (serve vLLM and issue
concurrent requests — a P1 task), not cutting the grid.

## 9. Day-by-day timeline

| Date | P1 (integrator) | P2 (data & labels) | P3 (LLM components) | Gate |
|---|---|---|---|---|
| **Thu 22 Oct** (tonight) | create GitHub repo from this folder, push, protect `main`, add teammates | clone, `make test`, `make demo`; request Kaggle GPU, download both datasets | clone, `make test`; Kaggle: install vLLM, run `python -m claimcheck.llm --smoke vllm` | **everyone green on `make demo`** |
| **Fri 23** | **contract freeze: PR window closes tonight**; review any schema PRs | run `01_inspect_schema.py` on all 3 real files, write `docs/SCHEMA_NOTES.md`, fix aliases | measure s/call; try dense retriever on fixtures | **schemas frozen** · real columns known |
| **Sat 24** | pipeline review; constraint parser vs real titles | `02_build_catalog.py` on real data (try `--limit` first); check category/price/colour coverage | first real-LLM run of `L1…L4` on fixtures; read raw outputs by eye | catalog v0 |
| **Sun 25** | harness on real catalog; throughput plan | `03` fit labels; `04` queries | tune verify/aspects prompts on catalog; compute estimate to team | compute estimate known |
| **Mon 26** | add concurrency if estimate is too high | `05` adversarial, `06` personas; hand-check 10 per adversarial type | verifier on `fit_claim_eval` (`fit_verifier_eval.py`) | **hand-checks done** |
| **Tue 27** | review samples, then **tell P2 to freeze** | `07_freeze.py` → commit `FROZEN.json` | — | **DATA FROZEN** |
| **Wed 28** | run own tier-1 configs on dev (`make run`: L2) | run own tier-1 configs on dev (L1, L4); then `make_label_sheet` and label | run own tier-1 configs on dev (L0, L3) | tier-1 runs done |
| **Thu 29** | `score_claims`, `aggregate` → first table; failure analysis; write mid-report | label claims (target 60 of 150 now) | read failures: where does V abstain wrongly? | results table |
| **Fri 30** | **submit mid-report + repo link** | — | — | **MID-SUBMISSION** |
| 31 Oct–2 Nov | tier-2 harness on `test`; dependencies final | label rest of claims + retrieval sheet | aspects, taste, occasion, tradeoff to final quality; `retrieval_eval` BM25 vs dense | components v1 |
| 3–8 Nov | run `L5–L8`, `F-*` on `test` (own configs) | run own configs; complete 150 claim labels × 2 annotators | run own configs | **code freeze Sun 8 Nov** |
| 9–12 Nov | `score_claims`, aggregate, Holm table, tier 3 | `judge_agreement`, retrieval labels → `retrieval_eval` | tier 3, sealed set prep | all runs done |
| 13–16 Nov | analysis, figures, error analysis (read 50 failures per key config) | report: data + labelling sections | report: components + ablation prose | draft |
| Tue 17 – Wed 18 Nov | **sealed set, once**, headline configs only; final numbers | proofread, reproduce a table from scratch on a clean clone | proofread | **numbers locked** |
| **Thu 19 Nov** | **submit** | | | **FINAL** |

Slack is deliberately small. If a gate slips, cut in this order: tier 3 → `F-X`/`L8` trade-off (stretch) → half of
tier-2 leave-one-out. **Never** cut: dev freeze, judge-agreement, Holm correction, or the sealed-set rule.

## 10. Repository layout and workflow

```
PLAN.md  README.md  CONTRIBUTING.md  STATUS.md  team.json  milestones.json  assignments.json  Makefile  pyproject.toml
docs/                  LAUNCH.md (lead's first-day steps), MESSAGES.md, INTEGRATION.md, TECHNICAL.md, DECISIONS.md (log every change to the plan), SCHEMA_NOTES.md, HANDCHECK.md, PROMPT_LOG.md (owners add)
TASKS/                 P1_integrator.md  P2_data_labels.md  P3_llm_components.md   <- your brief
src/claimcheck/        schemas config pipeline constraints candidates policy                       (P1)
                       review_retrieval aspects verify taste tradeoff llm                          (P3)
                       data_io bm25 textutil assign
  eval/                harness metrics stats aggregate                                             (P1)
                       score_claims judge_agreement fit_verifier_eval retrieval_eval               (P3)
                       make_label_sheet retrieval_sheet                                            (P2 uses)
data_scripts/          01_inspect_schema … 07_freeze                                               (P2)
data/raw/              downloads (git-ignored)      data/processed/   frozen artefacts (see CONTRIBUTING)
labels/                human label sheets (csv)     results/<split>/<config>/<owner>.jsonl + .manifest.json
tests/                 63 tests, fixtures, synthetic raw data — everything offline
```

**Results merge safely because:** each run writes `results/<split>/<config>/<owner>.jsonl` (one file per owner per
config — no merge conflicts) plus a manifest (git sha, model, retriever, **dataset hash**). `aggregate.py` unions owners,
drops runs on unfrozen data, and the harness **refuses to run** if the data no longer matches `FROZEN.json`. Details of
branches/PRs/ownership: `CONTRIBUTING.md`.

**Reproducibility:** temperature 0, seed 0, same model + quantisation + vLLM version for **everyone** (commit
`results/ENV.txt` = `pip freeze` once from the first Kaggle run and have the others match it). Different vLLM/quantisation
across accounts silently changes outputs and breaks paired comparisons.

## 11. Run recipe (Kaggle)

```
git clone <repo> && cd claimcheck && pip install -r requirements-run.txt
python -m claimcheck.llm --smoke vllm                                  # P3 first: does the model load & answer JSON?
export CLAIMCHECK_DATA=/kaggle/input/<our-processed-dataset>            # P2 uploads listings/reviews as a Kaggle dataset
make run OWNER=p1 SPLIT=dev TIER=1 LLM=vllm                            # my configs, resumable
make score SPLIT=dev LLM=vllm && make table SPLIT=dev
git add results && git commit && git push                              # results are small text files; commit often
```
Kaggle sessions die (≈9 h cap, T4). Always `--out results` under the repo and push before the session ends.

## 12. Risks and fallbacks

| Risk | Likelihood | Fallback |
|---|---|---|
| Real column names differ from this plan | high | `01_inspect_schema.py` first; aliases in `03`; `build_listing` in `02` (≤ 1 hour fix) |
| Too few priced, categorised clothing listings in `Amazon_Fashion` | medium | switch to `Clothing_Shoes_and_Jewelry`; or relax min-reviews to 6 |
| 7B model returns invalid JSON often | medium | `generate_json` already retries once; tighten prompts; count parse failures (they show up as `finished=False` or empty claims) |
| Compute does not fit | medium | concurrency (vLLM server + threads); then cut per section 9 order; never reduce queries below dev 60 / test 150 |
| Verifier abstains too much (H3) | medium | that *is* a finding; report the VSR vs action-correctness trade-off; threshold on confidence |
| Judge unreliable (low κ) | medium | report it; fall back to human labels on a larger sample; a stronger API judge on the sealed set if the course allows |
| Teammate agents change shared files | high | CODEOWNERS + PR review (CONTRIBUTING); `make test` in CI; frozen-data guard |
| Mid-submission scope misunderstood | medium | lead confirms the exact expectation with the course by 24 Oct |

## 13. Known limitations (say these in the paper before a reviewer does)

- Query text is templated; parser recall is by construction. Real-world phrasing is untested.
- Size constraints could not be supported by the data (section 4.3); fit is verified only as a review-grounded *claim*.
- Judge = same 7B model family as the system (mitigated by measured judge-agreement).
- Persona archetypes are rule-based (4); results on taste are indicative, not general.
- Prices are USD from Amazon and may be stale (2023 snapshot).
- The ablation grid has ~30 comparisons; we correct for it (Holm) and pre-registered hypotheses (section 7).
- Scaffold code for vLLM/transformers/dense retrieval was **never run on a GPU** by its author; expect small fixes.

## 14. Rules for AI agents (and humans)

1. **Do only what your brief in `TASKS/` says.** Touch only the files your track owns (section 8). Other files: open a PR comment, do not edit.
2. **Never change `schemas.py`, `config.py` flag names, or any function signature** without all three owners approving the PR.
3. **Never edit `data/processed/*` after `FROZEN.json` exists.** The harness will refuse to run, and rightly.
4. **Never run the `sealed` split** until the lead says "code freeze, run sealed". Never look at sealed queries.
5. **Never tune prompts or thresholds on `test`.** Use `dev`.
6. **Do not fabricate results, labels, URLs, or column names.** If you could not verify something, say so and mark it.
7. **Do not "fix" a failing metric by changing the metric.** Metric definitions live in section 6; changing them is a PR for all three.
8. Run `make test` before every commit. If it is red, fix it or revert — never commit red.
9. Commit small, commit often, push results files to your branch; never force-push `main`.
10. **A human commits and pushes.** Draft with an agent if you like; the owner reads the diff, runs `make test`, commits under their own identity and pushes. Agents never commit, push or open PRs for anyone.
11. Work that is not pushed to GitHub does not count: the lead checks `make progress REMOTE=1` against `milestones.json`.
10. When unsure which of two readings of this plan is right, stop and ask the human; do not guess silently.

## 15. Built to change — what to do when something breaks

Plans fail at the edges: a schema is not what we assumed, a backend will not start, someone is ill, Kaggle quota runs out.
The plan is fixed on **interfaces and measurements** (schemas, flag names, metric definitions, splits). It is deliberately loose
on **who does what and in what order**. Every change below is cheap *if made early and written down*, expensive if discovered at the end.

### 15.1 What the repo already gives you
- A configuration is only flags over one pipeline: adding, dropping or renaming a config is one entry in `config.py` (shared contract: all three approve).
- Results merge **across owners per config** (`aggregate.py`): a config can be split or finished by a different person.
  `make run OWNER=p3 EXTRA="--shard 1/2"` runs only half the queries; give each shard a different `OWNER`. Shards can be split across Kaggle accounts.
- `python -m claimcheck.assign --show | --move F-V --to p3 | --drop p2` reassigns configs (balanced by call-units) and keeps "every config exactly once" true (a test enforces it).
- Runs are resumable per owner file. **Handing a half-finished config to someone else:** the old owner pushes their `<owner>.jsonl`; the new owner
  `git mv`s it to `<newowner>.jsonl` and reruns the same command — only the missing queries run.
- `aggregate.py` **warns** when one config was produced with different git commits, models or retrievers; rerun those shards from the frozen commit before reporting.

### 15.2 If X happens, do Y

| Trigger | Response | Decides | Last safe date |
|---|---|---|---|
| A teammate is blocked or silent for 24 h | `assign --move` their pending configs; the backup (15.5) takes the track; hand over partial results as in 15.1 | lead | any time |
| Real Amazon/ModCloth columns differ from the plan | fix `build_listing` (`02`) / `FIELD_ALIASES` (`03`); record in `docs/SCHEMA_NOTES.md` | P2 | before freeze (Tue 27 Oct) |
| Too few priced, categorised listings (price rows < 15%) | switch to `Clothing_Shoes_and_Jewelry` or relax min-reviews to 6; re-run `02–06`; tell all | lead + P2 | before freeze |
| vLLM will not run on Kaggle | `--llm transformers` (4-bit; slower); keep the model identical for everyone | P3 | Mon 26 Oct |
| The 7B model is unusable (e.g. > 5% invalid JSON after prompt fixes) | the **one team-wide** switch to another model size; every run uses the same model, so decide before the freeze and rerun nothing that is not yet frozen | lead + P3 | Mon 26 Oct |
| Dense retriever fails or does not beat BM25 | default retriever = `bm25`; rename `F-BM25` to `F-DENSE`; rerun configs with R | lead | Sat 31 Oct |
| Compute does not fit | (1) concurrency, (2) shard over more accounts, (3) cut in the `section 9` order; never below dev 60 / test 150 queries | lead | Sun 25 Oct estimate; re-check Fri 30 Oct |
| A Kaggle account or quota is lost | `--shard` the owner's remaining configs across the others | lead | any time |
| Bug found in the frozen dataset | new freeze (`07`, new hash), rerun everything affected, note it in `docs/DECISIONS.md`; after the date at right, fix forward and list it under limitations | lead + P2 | Sun 1 Nov |
| A metric definition turns out wrong | PR approved by all three **before test runs start**; afterwards add the new metric labelled "post hoc", never replace the old one | all three | Mon 2 Nov |
| Add or drop a config | PR to `config.py` and `assignments.json`; keep H1–H7 numbering; Holm's count updates itself | lead | Sat 31 Oct |
| The course changes what the mid-submission must contain | lead edits section 2 and the timeline, tells both | lead | immediately |
| Someone's deadline slips | cut in the `section 9` order; never the dev freeze, judge agreement, Holm, or the sealed rule | lead | at the gate |

### 15.3 The change protocol (five steps, no exceptions)
1. **Say it in the team chat within an hour of knowing** — what broke, what you propose.
2. **One line in `docs/DECISIONS.md`**: date · what changed · why · who decided · what must be rerun.
3. If it touches a shared contract (`schemas.py`, flag names, signatures, metric definitions, section 6): **PR approved by all three**.
4. **Edit `PLAN.md`** in the same PR — agents read it first, so a stale plan misleads them.
5. **Rerun what the change invalidates** (table below), nothing more.

### 15.4 What a change invalidates

| You changed | Rerun |
|---|---|
| Vocabularies in `textutil.py`, constraint parser, query/persona/overlay generators | gold labels change: **re-freeze, then rerun everything** |
| Model, quantisation, vLLM version | everything |
| `policy.py` or `pipeline.py` logic | everything |
| `verify.py` prompt | every config with V on (L4–L8, F-C, F-A, F-M, F-O, F-X, S-RV, F-BM25) |
| `aspects.py`, `taste.py`, `tradeoff.py` | configs with that flag on |
| Retriever default or `review_retrieval.py` | configs with R on |
| Judge prompt (`score_claims.py`) | **rescore only** (`make score`), no model reruns |
| A metric or the stats code | **re-aggregate only** (`make table`) |

### 15.5 Staying in sync
- **Checking delivery:** `make progress REMOTE=1 BRANCHES=1` (lead) compares the repository and each person's `<track>/work` branch with `milestones.json` (merged to main / only on their branch / not done) and lists commits per person. Walkthrough in `docs/INTEGRATION.md`; launch steps in `docs/LAUNCH.md`.
- Each owner writes **3 lines in `STATUS.md` every evening**: done · blocked · tomorrow. The lead reads all three before sleeping; anything blocked > 24 h triggers 15.2.
- **Cross-cover:** tonight each person reads one other brief — P1 reads P2's, P2 reads P3's, P3 reads P1's — so any track can be covered for a day or two.
- Fixed checkpoints (10 minutes, same time daily): Fri 23, Tue 27, Wed 28, Thu 29 Oct and Sun 8 Nov are gate days; a gate not met is raised that day, not the next.
