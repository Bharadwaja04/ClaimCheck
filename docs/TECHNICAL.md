# ClaimCheck — technical readme (the plain-words README is ../README.md)

Evidence-grounded shopping recommendations: enforce hard constraints in code, verify every claim against customer
reviews, abstain or ask when evidence is thin. LMA Group Project 2026 — team *Prompt Engineers*.

**Start here → [`PLAN.md`](PLAN.md)** (the whole plan: data, metrics, benchmarks, 21-config ablation grid, timeline, rules).
Then your brief in [`TASKS/`](TASKS/). Workflow and merge rules: [`CONTRIBUTING.md`](CONTRIBUTING.md).

## 60-second check that your checkout works (no GPU, no data, no network)

```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
make test     # 62 tests
make demo     # all pipeline stages + harness + scoring + results table on a tiny hand-made catalog (mock LLM)
make configs  # the 21 ablation configurations
```
The mock LLM exercises every code path and says **nothing** about real quality — numbers from `make demo` are meaningless.
Real numbers need the Kaggle run recipe in `PLAN.md` section 11.

## Is everybody's work in? (lead)
`git pull && make progress REMOTE=1` compares what is on GitHub with `milestones.json` and lists who committed what. See `docs/INTEGRATION.md`.

## Layout
`src/claimcheck/` pipeline + components · `src/claimcheck/eval/` harness, metrics, stats, scoring ·
`data_scripts/` dataset construction (01 → 07) · `tests/` fixtures + tests · `results/` run outputs ·
`labels/` human-label sheets · `assignments.json` who runs which configs.

## Status of the scaffold (honest)
Verified here: all 21 configs run end to end on fixtures and on synthetic Amazon-shaped data; metrics, McNemar/Holm, the
frozen-data guard and resumable runs are unit-tested. **Not verified:** real Amazon/ModCloth column names and file URLs
(unreachable from the authoring workspace), the vLLM/transformers/sentence-transformers backends (never run on a GPU),
and real model quality. First jobs on real infrastructure are listed in each brief.
