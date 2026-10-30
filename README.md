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
No official results yet. Tables appear here once runs on the frozen dataset are scored (`make table`).
<!-- RESULTS:END -->

## Progress

<!-- PROGRESS:START -->
Status is generated from the repository: `make progress`, then `python -m claimcheck.progress --update-readme`.
<!-- PROGRESS:END -->

Deadlines: mid-submission Fri 30 Oct 2026 (working system plus first numbers), final Thu 19 Nov 2026.

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
make test      # all tests, offline
make demo      # whole pipeline on a tiny made-up catalog with a mock LLM (numbers are meaningless)
make configs   # list the 21 configurations
```
Real runs (Qwen2.5-7B on a Kaggle GPU) follow the recipe in `PLAN.md` section 11. Runs are resumable and write one file per owner per
configuration under `results/`; each carries a manifest with the git commit, model and dataset hash.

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

## Limitations (stated up front)

Query text is templated, so the constraint parser's recall is by construction. Size constraints are not supported by the data; fit is
checked only as a review-grounded claim. The judge is the same 7B model family as the system, so its reliability is measured against
human labels, not assumed. Persona archetypes are rule-based. Prices are a 2023 snapshot. See `PLAN.md` section 13.

## Team

Bharadwaj, Charan, Narsing.

Data: Amazon Reviews 2023 (McAuley Lab, UCSD); ModCloth and RentTheRunway fit data (via Kaggle).
