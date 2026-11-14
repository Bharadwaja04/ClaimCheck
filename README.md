# ClaimCheck

**Shopping recommendations that keep your constraints and only say what the reviews support.**

AI shopping assistants recommend products and state facts about them ("runs true to size", "soft cotton") that nobody checked,
and they quietly break the shopper's hard constraints (budget, brand, colour, category). ClaimCheck wraps an open 7B model
(`Qwen2.5-7B-Instruct`, no fine-tuning) in a pipeline that enforces constraints in plain code, retrieves customer reviews as
evidence, verifies every claim before it is said, and abstains or asks a question when the evidence is thin.

**Final report:** [`report/report.pdf`](report/report.pdf) (8 pages) and its supplement with all long tables
[`report/report_supplement.pdf`](report/report_supplement.pdf). LaTeX sources are next to them.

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
- **Test set:** 267 template-based questions in four kinds (constraint queries incl. impossible budgets, taste personas, adversarial, vague), split once into dev 68 / test 171 / sealed 28 and frozen on 27 Oct 2026 (data hash `1864cbd28f01c87d`). All reported numbers are on the 171 test questions. The sealed split has not been used.
- **Primary metric:** Verified Success Rate, success only if the system finished, took the right action, met every constraint, and made no unsupported claim. Also reported per constraint type: unsupported-claim rate, action correctness, taste accuracy, adversarial robustness, retrieval Recall@5 and MRR, and judge-versus-human agreement.
- **Statistics:** exact paired McNemar test with Holm correction over the 21 planned comparisons; seven hypotheses written down before any result (`PLAN.md` section 7, verdicts in the report).
- **Benchmarks:** our metric definitions follow ShoppingBench (ASR, constraint scores), Shopping Companion Bench (accuracy, success rate, judge reliability) and EComAgentBench (rubric accuracy incl. review-grounded opinions, finish rate). Same kinds of metrics, same definitions; **our numbers are not comparable to theirs** (different catalog, tasks and model). The comparison that matters is between our own configurations. Details: `PLAN.md` sections 5 and 6.

## Results

All numbers are on the **171 test questions**, one run per configuration, percentages. VSR = Verified Success Rate (main metric). *Strict VSR* does not count a recommendation that carries no checked claim. Full 21-row table, 21 paired tests, per-filter accuracy and baselines: `results/summary_test.md`, `results/summary_test_compare.csv`, `results/summary_test_companion.md`, and the report supplement.

| Configuration | VSR | Strict VSR | Right action | No limit broken | Unsupported claims | Model calls |
|---|---|---|---|---|---|---|
| L0 plain model | 13.5 | 13.5 | 76.0 | 55.4 | 78.6 | 1.0 |
| L1 + search tool (T) | 24.6 | 24.6 | 76.6 | 67.6 | 70.1 | 2.0 |
| L2 + code constraints (C) | 34.5 | 34.5 | 87.7 | 99.3 | 71.3 | 1.9 |
| L3 + review evidence (R) | 32.7 | 32.7 | 88.3 | 99.3 | 71.5 | 1.9 |
| L4 + claim checking (V) | 55.0 | 40.9 | 75.4 | 99.3 | 35.2 | 4.1 |
| L5 + aspects (A) | 51.5 | 35.7 | 80.1 | 100 | 43.1 | 7.1 |
| L6 + taste memory (M) | 56.7 | 39.8 | 78.4 | 100 | 36.7 | 8.2 |
| L7 + occasion question (O) | 64.9 | 49.7 | 87.7 | 100 | 33.9 | 7.7 |
| **L8 full system (+ trade-off note X)** | **67.3** | **48.0** | **88.9** | **100** | **32.5** | 5.2 |
| F-C / F-R / F-V (full minus one) | 43.3 / 43.3 / 39.2 | 28.7 / 43.3 / 39.2 | 74.3 / 95.3 / 95.3 | 66.9 / 99.3 / 99.3 | 30.7 / 69.3 / 74.5 | 6.5 / 2.9 / 2.9 |
| F-BM25 (keyword review search) | 69.6 | 52.0 | 82.5 | 100 | 21.5 | 7.5 |
| KW (keyword search, no model) | 39.8 | 0.0 | 77.8 | | | 0 |
| KW+C (keyword + same filter, no model) | 87.1 | 11.1 | 88.9 | | | 0 |

What the numbers say (details and statistics in the report):
- The full system reaches 67.3% VSR against 13.5% for the plain model (Holm p = 3e-21; 98 questions better, 6 worse).
- Three parts carry most of the gain: the code constraint filter, review evidence together with claim checking, and the clarifying question for vague requests (0 of 13 handled without it, 13 of 13 with it). Removing any of the first three costs 24 to 28 points (significant after correction).
- Aspect summaries and taste memory change VSR by 5 to 10 points that cannot be separated from chance with 171 questions; we report them as null results.
- **An honest caveat:** keyword search plus the same code filter reaches a higher plain VSR (87.1%) because a recommendation that states nothing cannot state anything unsupported; on strict VSR the order reverses (L8 48.0%, KW+C 11.1%). L0 and L8 are not "worst" and "best" systems, they are the two ends of one ladder.
- Gender filter: the frozen system has none; an optional filter added after the freeze is off in all reported runs (`results/gender_check.md`).

Judge reliability (`docs/JUDGE_AGREEMENT.md`, per-row table `labels/judge_agreement_rows.csv`): two annotators agree on 26 of 30 doubled claims (86.7%, Cohen's kappa 0.61); the judge agrees with annotator 1 on 90.0% of 150 claims (kappa 0.73) and with annotator 2 on 86.7% of 30 (kappa 0.61), the same as human versus human. The judge is somewhat lenient (it accepted 9 of the 28 claims annotator 1 found unsupported), so success rates are somewhat optimistic.

## Status

Complete for the final submission (15 Nov 2026): data frozen and hashed, all 21 configurations run on the test split with the frozen code and scored, baselines without a model run, report and supplement written, demo ready. The sealed split has not been touched. Earlier dev-split numbers and the milestone list are in `docs/MID_REPORT.md` and `STATUS.md`.

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
make test      # all tests, offline
make demo      # whole pipeline on a tiny made-up catalog with a mock LLM (numbers are meaningless)
make configs   # list the 21 configurations
```

Open `demo/replay.html` in a browser to see five recorded test-set runs (plain model next to ClaimCheck). It replays saved results and calls no model.

## Interactive demo (Streamlit)

One shopper request, nine answers: the plain model (L0) up to the full ClaimCheck system (L8), side by side.

```bash
pip install -r requirements-demo.txt
streamlit run demo/app.py
```

- **Replay page (works on any laptop, no GPU, no model):** pick any of the 171 test questions and see a comparison table (action, product, price, limits kept, claims judged, verified success) plus two answers side by side, from the real recorded runs of L0 to L8 (temperature 0). These are the runs behind the report's numbers. `demo/ladder_test.json` is built from the committed result files with `python scripts/build_ladder_data.py --listings <path to listings.jsonl>`.
- **Gender filter page (no model, needs `data/processed/listings.jsonl`):** type a request such as `blue shirt for women under $25` and see the candidates without and with the gender filter side by side.
- **Live page (needs a GPU machine with vLLM and the frozen data):** type your own request; the real pipeline runs L0 to L8 on it (1 to 2 minutes). Start with `CLAIMCHECK_DATA=data/processed streamlit run demo/app.py`. If the model cannot load, the tab says so and the Replay tab still works.
- The same recorded answers as tables: `report/ladder_report.pdf` (built by `python scripts/ladder_report.py`).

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
| `notebooks/p1_judge_agreement_notebook.ipynb` | judge versus human labels (150 claims, 30 doubled) |
| `notebooks/p1_baselines_notebook.ipynb`, `p1_live_demo_notebook.ipynb` | no-model baselines; live demo on Kaggle |

**6. Baselines without a model, judge reliability, demo data.**

```bash
python scripts/baselines.py --results results --split test --data-dir data/processed --out results/baselines     # KW and KW+C (CPU)
python data_scripts/09_judge_agreement.py --llm vllm --data-dir data/processed   # judge vs human labels (GPU); writes labels/judge_agreement_rows.csv
python scripts/build_ladder_data.py --listings data/processed/listings.jsonl      # demo/ladder_test.json from the committed results
python -m pytest -q                                                              # offline tests
```

Dataset (Kaggle): https://www.kaggle.com/datasets/maramcharanteja/claimcheck-data/

## Repository map

| Path | What is there |
|---|---|
| `PLAN.md` | The full plan: data, metrics, 21-configuration grid, timeline, risks, rules |
| `TASKS/` | One brief per track (lead, data and labels, AI components) |
| `src/claimcheck/` | Pipeline and components; `eval/` has harness, metrics, statistics, scoring |
| `data_scripts/` | Dataset construction, steps 01 to 07, ending in a frozen, hashed dataset |
| `tests/` | Fixtures and tests, all offline |
| `results/` | Run outputs per configuration (`results/test/<config>/`), summary tables, baselines, benchmark LLM table (`benchmark_llms.csv`), gender check |
| `labels/` | Human labels: 150 claims (annotator 1), 30 doubled (annotator 2), retrieval labels |
| `scripts/` | Baselines, ladder data/report builders, gender check, data profile |
| `notebooks/` | Kaggle notebooks (runs, scoring, baselines, judge agreement, live demo) |
| `docs/` | Decision log, schema notes, prompt log, integration and launch notes |
| `demo/` | `app.py`: Streamlit demo (replay of all 171 test questions L0 to L8, gender filter page, live page); `replay.html`: five recorded runs (offline) |
| `report/` | Final report `report.pdf` (8 pages), `report_supplement.pdf` (full tables), `ladder_report.pdf` (same questions answered by L0 to L8), LaTeX sources |

## Limitations (stated up front)

Query text is templated, so the constraint parser's recall is by construction. Size constraints are not supported by the data; fit is
checked only as a review-grounded claim. The frozen system has no gender filter ("for men" was not enforced; no test question asks for a gender, so the reported numbers are unaffected). An optional gender filter was added after the freeze (`Deps.gender_filter`, off in every reported run; on in the live demo; `python scripts/gender_check.py` shows the effect without a model: opposite-gender candidates 50.5% -> 0% for "for men" requests). The judge is the same 7B model family as the system, so its reliability is measured against
human labels, not assumed. Persona archetypes are rule-based. Prices are a 2023 snapshot. See `PLAN.md` section 13.

## Team

Team *Prompt Engineers*: Vadali S S Bharadwaja (2025204012), Maram Charan Teja (2025201010), Madaka Narasinga Rao (2025201011).

Data: Amazon Reviews 2023 (McAuley Lab, UCSD); ModCloth and RentTheRunway fit data (via Kaggle).
