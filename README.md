# ClaimCheck

**Shopping recommendations that keep your constraints and only say what the reviews support.**

AI shopping assistants recommend products and state facts about them ("runs true to size", "soft cotton") that nobody checked,
and they quietly break the shopper's hard constraints (budget, brand, colour, category). ClaimCheck wraps an open 7B model
(`Qwen2.5-7B-Instruct`, no fine-tuning) in a pipeline that enforces constraints in plain code, retrieves customer reviews as
evidence, verifies every claim before it is said, and abstains or asks a question when the evidence is thin.

Course project (LMA Group Project 2026), team *Prompt Engineers*. We do not claim one clever model. We claim, with statistics,
**which additions help, by how much, and where each one breaks**, using one shared pipeline and 21 configurations on one fixed test set.

## How it works

```
 user turns ─► [O] ask one question if style/occasion is vague ─► [M] update taste profile
   [T] LLM writes a search call ─► catalog search (BM25 top-20) ─► [C] hard constraints filter the pool (pure Python)
   [M] taste rerank ─► LLM picks one listing, seeing [R] retrieved review excerpts and [A] aspect summary
   [V] extract claims ─► find evidence ─► verify each ─► answer built only from supported claims
   [X] trade-off note ─► policy (code, not LLM) ─► recommend | abstain | clarify
```

Each letter is a switch. A configuration is just a set of switches over the same code, so the 21 configurations are
comparable by construction. Full table of switches: [`PLAN.md`](PLAN.md) section 3.

In plain words, the switches are:

| Switch | What it adds |
|---|---|
| T | the model rewrites the request into a search query (search tool) |
| C | plain code removes every product that breaks a hard limit: price, brand, colour, material, category (constraint filter) |
| R | customer review excerpts are shown to the model as evidence |
| V | every claim in the answer is checked against the reviews before it is said (claim checking) |
| A | a short summary of what reviewers say about each aspect (fit, comfort, quality) |
| M | the shopper's taste is remembered and used to re-rank |
| O | the system asks one question when the request is too vague |
| X | one sentence on the trade-off against the runner-up product |

## What we evaluate

| Question | Configurations |
|---|---|
| What does each component add, in order? | Nine steps from the plain model (`L0`) to everything on (`L8`): plain model, plus search tool, plus constraint filter, plus review evidence, plus claim checking, and so on |
| What breaks if one component is removed? | Take out one component from the full system (`F-C F-R F-V F-A F-M F-O F-X`) |
| What does a component do alone? | Add one component to the plain model (`S-R S-RV S-M S-O`) |
| What is the smarter review search worth? | Full system with simple keyword search instead (`F-BM25`) |

- **Data:** Amazon Reviews 2023, category `Clothing_Shoes_and_Jewelry` (the `Amazon_Fashion` category had too few priced products): 4,000 adults' everyday clothing products with their customer reviews. Kids' items, sleepwear, swimwear, underwear, costumes and similar are left out. ModCloth and RentTheRunway fit labels are only used to sanity-check the claim checker.
- **Test set:** about 270 questions in six kinds (easy and hard constraint queries, unsatisfiable, vague, taste personas, adversarial), split dev 25% / test 64% / sealed 10%. The sealed split is opened once, after code freeze.
- **Primary metric:** Verified Success Rate, success only if the system finished, took the right action, met every constraint, and made no unsupported claim. Also reported per constraint type: unsupported-claim rate, action correctness, taste accuracy, adversarial robustness, retrieval Recall@5 and MRR, and judge-versus-human agreement.
- **Statistics:** paired McNemar test with Holm correction over about 30 comparisons; seven hypotheses written down before any result (`PLAN.md` section 7).
- **Benchmarks:** our metric definitions follow ShoppingBench (ASR, constraint scores), Shopping Companion Bench (accuracy, success rate, judge reliability) and EComAgentBench (rubric accuracy incl. review-grounded opinions, finish rate). Same kinds of metrics, same definitions; **our numbers are not comparable to theirs** (different catalog, tasks and model). The comparison that matters is between our own configurations. Details: `PLAN.md` sections 5 and 6.

## Results

<!-- RESULTS:START -->
**Dev split (development numbers, not final).** Same questions for every configuration; see `PLAN.md` section 6 for the metric definitions.

| config | n | VSR | action_correctness | adversarial_robustness | avg_first_clarify_turn | avg_llm_calls | claims_scored_frac | constraint_acc_brand | constraint_acc_category | constraint_acc_colour | constraint_acc_material | constraint_acc_price | constraint_violation_free | finish_rate | n_persona | taste_acc_all | taste_acc_rec | unsupported_claim_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| L0: plain model | 68 | 0.147 | 0.779 | 0.333 |  | 1.015 | 1.000 | 1.000 | 0.811 | 0.851 | 0.786 | 0.653 | 0.527 | 1.000 | 8 | 0.375 | 0.375 | 0.697 |
| L1: plus search tool | 68 | 0.250 | 0.765 | 0.500 |  | 2.000 | 1.000 | 1.000 | 0.907 | 0.917 | 0.857 | 0.660 | 0.600 | 1.000 | 8 | 0.375 | 0.375 | 0.612 |
| L2: plus constraint filter | 68 | 0.265 | 0.897 | 0.500 |  | 1.882 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 8 | 0.500 | 0.500 | 0.800 |
| L3: plus review evidence | 68 | 0.324 | 0.897 | 0.667 |  | 1.882 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 8 | 0.625 | 0.625 | 0.700 |
| L4: plus claim checking | 68 | 0.544 | 0.706 | 0.500 |  | 4.118 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 8 | 0.500 | 0.800 | 0.277 |
<!-- RESULTS:END -->

## Progress

<!-- PROGRESS:START -->
Generated 2026-10-30 from the repository (`make progress`). Only what is merged and committed counts.

| Owner | Milestone | Due | Status |
|---|---|---|---|
| Bharadwaj (P1) | CI workflow on main (runs make test) | 2026-10-23 | done |
| Bharadwaj (P1) | Own first-stage runs complete on dev (L2: plus constraint filter), frozen data | 2026-10-29 | done |
| Bharadwaj (P1) | Mid-report written (docs/MID_REPORT.md) | 2026-10-30 | done |
| Bharadwaj (P1) | Own runs complete on test | 2026-11-12 | open |
| Bharadwaj (P1) | Final comparison table with Holm-adjusted p | 2026-11-16 | open |
| Bharadwaj (P1) | Sealed split run once for L0: plain model L4: plus claim checking L8: full system | 2026-11-18 | open |
| Charan (P2) | Real schemas inspected (docs/SCHEMA_NOTES.md) | 2026-10-23 | done |
| Charan (P2) | Hand-check of adversarial cases and personas (docs/HANDCHECK.md) | 2026-10-26 | done |
| Charan (P2) | Data frozen and FROZEN.json committed (all three splits present) | 2026-10-27 | done |
| Charan (P2) | 60 of 150 claim labels filled | 2026-10-29 | overdue |
| Charan (P2) | Own first-stage runs complete on dev (L1: plus search tool, L4: plus claim checking), frozen data | 2026-10-29 | done |
| Charan (P2) | All 150 claim labels filled | 2026-11-05 | open |
| Charan (P2) | 100+ retrieval labels collected | 2026-11-05 | open |
| Charan (P2) | Judge agreement reported (docs/JUDGE_AGREEMENT.md) | 2026-11-12 | open |
| Charan (P2) | Own runs complete on test | 2026-11-12 | open |
| Narsing (P3) | Real model runs; environment pinned (results/ENV.txt mentions vllm) | 2026-10-23 | done |
| Narsing (P3) | Seconds per call and JSON failure rate reported (docs/SPEED.md) | 2026-10-25 | done |
| Narsing (P3) | Prompt log started (docs/PROMPT_LOG.md) | 2026-10-27 | done |
| Narsing (P3) | Own first-stage runs complete on dev (L0: plain model, L3: plus review evidence), frozen data | 2026-10-29 | done |
| Narsing (P3) | BM25 vs dense Recall@5 and MRR reported (docs/RETRIEVAL_EVAL.md) | 2026-11-02 | open |
| Narsing (P3) | Own runs complete on test | 2026-11-12 | open |

11 of 21 milestones done, 1 overdue.
<!-- PROGRESS:END -->

Deadlines: mid-submission Fri 30 Oct 2026 (working system plus first numbers), final submission Sun 15 Nov 2026.

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
make test      # all tests, offline
make demo      # whole pipeline on a tiny made-up catalog with a mock LLM (numbers are meaningless)
make configs   # list the 21 configurations
```

Open `demo/replay.html` in a browser to see five recorded test-set runs (plain model next to ClaimCheck). It replays saved results and calls no model.

## Reproduce our results

Everything below is what we ran. The plain-code steps work on any computer; the model steps need a GPU (we used a free Kaggle **GPU T4 x2** session).

**1. Code.** Clone this repository. All reported test results were produced with the code at commit `73b5eff` (`src/` is identical to it on `main`). The six configurations without claim checking (`L0 L1 L3 S-M S-O S-R`) ran on the earlier commit `4b5dc29`: that commit differs from `73b5eff` only in the claim sorter (`verify.py`) and the judge (`score_claims.py`), neither of which those configurations use for their answers. Each result file has a `*.manifest.json` with the commit, data hash and model.

**2. Data.** The frozen dataset is on Kaggle: https://www.kaggle.com/datasets/maramcharanteja/claimcheck-data/ (Amazon Reviews 2023, `Clothing_Shoes_and_Jewelry`, 4,000 listings, 165,852 reviews, 267 questions: dev 68 / test 171 / sealed 28). The small files are committed in `data/processed/` (`FROZEN.json`, `queries.jsonl`, personas, planted overlay reviews, retrieval labels). The two large files, `listings.jsonl` and `reviews.jsonl`, are not in git: download them from the Kaggle dataset into `data/processed/`. The harness refuses to run unless the data hash equals `1864cbd28f01c87d` (the value in `FROZEN.json`). `data_scripts/` (steps 01 to 07) shows how the dataset was built.

**3. Environment.** `pip install -r requirements-run.txt` (pinned: vLLM 0.32.0, torch 2.13.0, transformers 5.16.1, sentence-transformers 5.7.0), then `pip uninstall -y torchaudio` (vLLM does not start with it). The complete package list of our Kaggle session is `results/ENV.txt`. The model is `Qwen2.5-7B-Instruct-AWQ`, no fine-tuning, temperature 0, seed 0.

**4. Run configurations.** One command runs any list of the 21 configurations on the test questions; it is resumable (rerun the same command after a crash):

```bash
PYTHONPATH=src python -m claimcheck.eval.harness --configs L0,L4,L8 --split test --owner me --llm vllm --data-dir data/processed
```

Our assignments are in `assignments.json`; `make run OWNER=p1 SPLIT=test TIER=3 LLM=vllm` runs one person's list. Output: `results/test/<config>/<owner>.jsonl` (one line per question) and a manifest. The sealed split is for one final run of `L0 L4 L8` only (`--split sealed`).

**5. Judge and tables.**

```bash
PYTHONPATH=src python -m claimcheck.eval.score_claims --results results --split test --llm vllm --data-dir data/processed   # judge every recommended answer (needs the GPU)
PYTHONPATH=src python -m claimcheck.eval.aggregate    --results results --split test --data-dir data/processed --out results/summary
PYTHONPATH=src python scripts/companion_metrics.py     --results results --split test --data-dir data/processed --out results/summary
```

Run the judge before the tables: without the judge scores the table cannot see any unsupported claim. The tables are `results/summary_test.md` (main table, McNemar tests with Holm correction) and `results/summary_test_companion.md` (strict success rate, share of answers with no checked claim).

**Kaggle notebooks** (open in Kaggle, settings: GPU T4 x2, Internet on, secret `GITHUB_TOKEN`, add the `claimcheck-data` dataset as input):

| Notebook | What it does |
|---|---|
| `notebooks/p1_kaggle_run.ipynb`, `p3_kaggle_run.ipynb` | clone, install pinned packages, check the data hash, run a person's configurations, pack the results |
| `notebooks/p1_score_test_notebook.ipynb` | judge all test results, build the tables, pack the scored files |
| `notebooks/p3_component_check.ipynb`, `p3_majority_check.ipynb` | component checks used for the claim-checking rule |

Dataset (Kaggle): https://www.kaggle.com/datasets/maramcharanteja/claimcheck-data/

## Repository map

| Path | What is there |
|---|---|
| `PLAN.md` | The full plan: data, metrics, 21-configuration grid, timeline, risks, rules |
| `TASKS/` | One brief per track (lead, data and labels, AI components) |
| `src/claimcheck/` | Pipeline and components; `eval/` has harness, metrics, statistics, scoring |
| `data_scripts/` | Dataset construction, steps 01 to 07, ending in a frozen, hashed dataset |
| `tests/` | Fixtures and tests, all offline |
| `results/`, `labels/` | Run outputs; human label sheets |
| `docs/` | Decision log, schema notes, prompt log, integration and launch notes |
| `demo/` | `replay.html`: five recorded runs, plain model next to ClaimCheck (offline) |
| `report/` | Final report (LaTeX source) |

## Limitations (stated up front)

Query text is templated, so the constraint parser's recall is by construction. Size constraints are not supported by the data; fit is
checked only as a review-grounded claim. The judge is the same 7B model family as the system, so its reliability is measured against
human labels, not assumed. Persona archetypes are rule-based. Prices are a 2023 snapshot. See `PLAN.md` section 13.

## Team

Bharadwaj, Charan, Narsing.

Data: Amazon Reviews 2023 (McAuley Lab, UCSD); ModCloth and RentTheRunway fit data (via Kaggle).
