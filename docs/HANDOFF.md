# Handoff note for the lead's assistant (P1, Bharadwaj)

Written Fri 30 Oct 2026, about 12:10 IST, when the previous assistant session ran out of context.
Read this file first, then `STATUS.md`, `PLAN.md` (sections 5, 6, 7, 13), `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`.
Internal working note: safe to delete after the project.

## 1. What this project is
ClaimCheck AI: a shopping assistant for clothing. One pipeline, many configurations. Model: Qwen2.5-7B-Instruct-AWQ
via vLLM on Kaggle T4, no fine-tuning. We run a 21-configuration ablation study and report which parts help.
Repo: https://github.com/Bharadwaja04/claimcheck. Team "Prompt Engineers", LMA Group Project 2026.

| Person | Track | Owns |
|---|---|---|
| Bharadwaj (user, GitHub Bharadwaja04) | P1 lead / integrator | pipeline.py, policy.py, eval/, PLAN, docs, CI, progress tool, notebooks for his runs |
| Charan (CharanTeja2232) | P2 data and labels | data_scripts/, data/processed, FROZEN.json, human claim labels, L1 and L4 dev runs |
| Narsing | P3 LLM components | llm.py, verify.py, score_claims.py judge, prompts log, speed docs, L0 and L3 runs |

## 2. Deadlines
- **Today Fri 30 Oct, 11:59 pm IST: mid-submission report. ONE submission per team, must include the GitHub repo link.**
  The course's exact required contents are unknown (user said "we will ask, or just give the progress with the link").
- Sat 31 Oct: last day to add or drop a configuration (PLAN section on plan changes).
- Sun 1 Nov: Narsing's aspects, taste and trade-off components due.
- Sun 8 Nov: code freeze. 12 Nov: own configs on test. 16 Nov: final table with Holm-adjusted p.
- Tue 17 / Wed 18 Nov: sealed split, only on the lead's instruction. Thu 19 Nov: final report.

## 3. Standing rules from the user (do not break)
1. Never touch `data/processed/queries.jsonl` or anything frozen (`FROZEN.json`, dataset hash 1864cbd28f01c87d).
2. Teammates' commits and pushes must come from their own accounts. Never commit or push as them. Never push to `main`;
   work goes branch -> PR -> code-owner review -> CI `test` -> merge commit (not squash). The user does the git pushes.
3. `test` split is opened once, after code freeze. `sealed` is never looked at unless the lead says so. No tuning on test.
4. Everything the user submits or that goes in the README must be in plain, simple technical English. Do not use the
   codes L0, L1 in public text: say "plain model", "plus search tool", "plus constraint filter", "plus review evidence",
   "plus claim checking". (`src/claimcheck/progress.py` has a `PLAIN` dict that does this for the README.)
5. Never ask for, store or write passwords or tokens. If the user pastes one by mistake, tell them to rotate it.
6. Explain things to the user in short, simple, normal-talking English. No wall of text. Say which option you pick and why.

## 4. Where we are (30 Oct, about 12:10 IST)
Merged to main: frozen data (PR #9), Narsing's verifier v2.4, judge v2, L0 and L3 dev results (PR #8), official L2 dev
results, notebooks, README/PLAN data-source corrections. Local branch `p1/work` is at b53f1f0 ("Add first dev results to
README"); check `git status` and `git fetch` to see whether it is pushed and merged. `.DS_Store` files must not be committed.

Dev results so far (68 queries, judge = same Qwen at temperature 0):

| Run | VSR | Right action | Constraint-violation-free | Unsupported-claim rate | Adversarial (n=6) | Taste (n=8) |
|---|---|---|---|---|---|---|
| plain model (L0) | 14.7% | 77.9% | 52.7% | 69.7% | 33% | 37.5% |
| + constraint filter (L2) | 26.5% | 89.7% | 100% | 80.0% | 50% | 50% |
| + review evidence (L3) | 32.4% | 89.7% | 100% | 70.0% | 67% | 62.5% |

NOT yet in the repo: official dev results for "plus search tool" (L1) and "plus claim checking" (L4), both Charan's, overdue.
His 60 of 150 human claim labels are also overdue. Check `results/dev/` and `git log origin/main`.

### What the data says
1. Plain code fixes constraints completely (price 65% -> 100%, violation-free 53% -> 100%). Solid; not judge-dependent.
2. After that, the main failure is unsupported or contradicted claims: about 5 claims per answer, ~70% accepted, so 70-80%
   of answers have at least one bad claim. Hence low VSR even with correct constraints.
3. Review evidence helps a little (80% -> 70% answers with a bad claim; L3 vs L2 not significant, McNemar p = 0.42, 9 vs 5
   discordant). With n=68 only large effects can be shown.
4. Early signal for claim checking, from Narsing's dev check (not an official run, verifier v2.3+v2.4): answers with a
   claim the judge rejects dropped from about 70% (L3) to about 30% (L4). Official L4 numbers are needed before claiming it.
5. L2 cannot ask clarifying questions (5 vague queries wrongly answered) and cannot catch conflicting-instruction traps.

### Caveats to state honestly
- Judge noise: example c0133 "The skirt is not from zeagoo." judged contradicted although the brand filter excluded it;
  c0106 "The hoodie is white." judged contradicted for a listing titled "White Maple Leaf Hoodie". Unsupported rates may be
  overstated, so trust direction more than exact percentages. Narsing estimates ~3% judge error; human labels will measure it.
- The judge shares the `claim_kind` regex with the verifier, so it is not fully independent. Patterns were tuned on dev.
- Adversarial (n=6) and taste (n=8) cells are examples, not statistics. Colour is known for only ~14% of listings.
- Decision logged 30 Oct (docs/DECISIONS.md): the "clear majority of reviews decides support or contradict" rule is NOT
  applied to the mid-submission dev runs. Apply it after 30 Oct and before any test run: Narsing defines the numbers
  (told "by Monday"), update verify.py and the judge (v2.5), Charan updates labels, rerun L4 and later, rescore once.

## 5. Benchmarks considered (PLAN section 5)
Three published benchmarks; we copy their metric definitions, we do NOT claim comparable numbers (different catalog,
tasks, model). The comparison that matters is between our own 21 configurations on one fixed test set.
- ShoppingBench (arXiv 2508.04266): absolute success rate, constraint scores -> our VSR and per-type constraint accuracy.
- Shopping Companion Bench (2603.14864): accuracy, success rate, judge-reliability (OPC / iPAR / PAR) -> taste accuracy, judge agreement.
- EComAgentBench (2606.17698): rubrics incl. review-grounded opinions, finish rate -> unsupported-claim rate, finish rate.
Re-check the exact metric wording in the papers before quoting them in the report.
Data: Amazon Reviews 2023 `Clothing_Shoes_and_Jewelry` (4,000 adult everyday-clothing listings, 165,852 reviews, 267 queries:
dev 68 / test 171 / sealed 28, 30 personas). ModCloth and RentTheRunway only for a verifier sanity check.
Hypotheses H1-H7 are in PLAN section 7; each needs a one-line verdict (true / false / inconclusive) at the end.

## 6. To do, in order
1. Today: ask Charan again for L1 and L4 dev results and the 60 labels. Fallback decision at ~2 pm IST: if not in, write the
   report with the three scored runs and say L1 and L4 are pending.
2. When his results are merged (`git checkout main && git pull`): run `notebooks/p1_score_notebook.ipynb` on Kaggle
   (resumable, scores only new queries), download `p1_score.zip`, copy the `*.scored.jsonl` files into `results/dev/...`, then
   `PYTHONPATH=src python3 -m claimcheck.eval.aggregate --results results --split dev --data-dir <frozen data dir> --out results/summary_dev` (see Makefile line 48; the scoring notebook runs the same) and
   `PYTHONPATH=src python3 -m claimcheck.progress --update-readme` (never with `--authors-only`).
3. Write `docs/MID_REPORT.md` (milestone p1-mid-report, min 1,500 bytes), plain English: setup paragraph; 5-row table
   (plain model, plus search tool, plus constraint filter, plus review evidence, plus claim checking) with VSR and per-type
   constraint accuracy; 3-5 real failure examples taken from `final_text` in the scored files (with query ids);
   caveats from section 4 above; GitHub link. Confirm what the course requires.
4. Update STATUS.md (P1 line), commit, PR, merge, then submit ONCE before 11:59 pm IST and tell the user to confirm only one teammate submits.
5. After submission: L5, L8, F-V, F-X, S-RV runs (P1's list); review-majority rule change; test runs after code freeze.

## 7. Practical notes
- Git/CI: protected main, merge commits, CODEOWNERS review. Remind teammates by message, never act as them.
- Run commands from the repo root with `PYTHONPATH=src python3 -m claimcheck.<module>` (plain `python3 -m` fails: package not installed).
- Tests: no pytest in the device VM's system python; a venv was used at /tmp/ccv (may be gone). `make test` on the user's machine.
- Kaggle: GPU T4 x2, Internet On, secret `GITHUB_TOKEN` (classic token, `repo` scope), Charan's `claimcheck-data` dataset as input.
- The device VM cannot reach GitHub. The Makefile is protected. Files written via the device shell land in the user's repo
  folder; the user commits them.
- Config naming: ladder L0 base, L1 +T search, L2 +C filter, L3 +R reviews, L4 +V claim checking, L5 +A aspects, L6 +M taste,
  L7 +O clarify, L8 full (+X trade-off). Assignments: p1 `L2 L5 L8 F-V F-X S-RV`; p2 `L1 L4 L7 F-R F-O S-R F-BM25`;
  p3 `L0 L3 L6 F-C F-A F-M S-M S-O`.
