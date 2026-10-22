# Brief — P1: Integrator & pipeline owner (team lead)

**You are the person who makes three people's work into one repo and one set of numbers.** Read `PLAN.md` fully first.

## How your work is checked (so nobody has to ask "is it done?")
Your work counts **only when it is committed and pushed to GitHub by you, from your own account**. The lead runs
`make progress REMOTE=1`, which reads the repository against `milestones.json` (your rows are the `p1` ones) and lists who committed what.
- Push at least once a day, small commits, through a pull request (see `CONTRIBUTING.md`). Unpushed files on your laptop or in a Kaggle session do not exist for the team.
- Set your identity once: `git config user.name "Your Name"` and `git config user.email <the email on your GitHub account>`. The tool matches commits to you by that name or email (`team.json`).
- Your assistant may draft code, but **you** read the diff, run `make test`, commit and push. Do not let an agent commit or push for you.
- Append 3 lines to `STATUS.md` every evening.

## You own
`schemas.py`(shared) · `config.py`(shared) · `pipeline.py` · `constraints.py` · `candidates.py` · `policy.py` · `data_io.py` ·
`eval/harness.py` · `eval/metrics.py` · `eval/stats.py` · `eval/aggregate.py` · `Makefile` · `main` branch · the final tables.

## You run (Kaggle, your compute)
`L2 L5 L8 F-V F-X S-RV` (L2 = base + search tool + constraint filter) — `make run OWNER=p1 SPLIT=dev TIER=1 LLM=vllm` runs just your 30 Oct config, L2. Full list: `python -m claimcheck.assign p1`.

## Tasks in order
0. **Every day:** `git pull && make progress REMOTE=1` and read `docs/INTEGRATION.md` (how to check teammates' work and build on top of it). Fill `team.json` (tracks, git name fragments, GitHub handles) tonight.
1. **Tonight (Thu 22).** Follow `docs/LAUNCH.md` step by step: collect GitHub details, fill `team.json` and `CODEOWNERS`, create the empty private repo, run `scripts/launch.sh <url>` (first commit as you, pushes `main` and each person's `p1/work`, `p2/work`, `p3/work`), protect `main`, check CI is green, then send message 2 from `docs/MESSAGES.md`. Done when all three are green on `make test && make demo`.
2. **Fri 23 — contract freeze.** Review any schema/signature PRs; at midnight no more shared-contract changes without all-three approval.
3. **Fri–Sat — real-title check of the constraint parser.** When P2 delivers the first real catalog, print 50 random titles with
   their parsed `colors/materials/category`; fix `textutil` vocabularies where they miss obvious cases (e.g. colours like
   "heather grey", categories like "tank top" → add a canonical category or consciously exclude). Any vocabulary change **must
   happen before the freeze** — it silently changes gold labels.
4. **Sat–Mon — throughput.** Wait for P3's seconds-per-call. Compute `calls/run × queries × s/call` for your configs. If the study does
   not fit in the budget: serve vLLM as an OpenAI-compatible server and make `harness.py` issue **concurrent** requests (thread
   pool across queries; the `LLMClient` interface does not change). Verify outputs are identical to the sequential run on 20 queries.
5. **Tue 27 — tell P2 to freeze** after you and P3 each eyeball 10 queries, 5 personas, 3 adversarial cases.
6. **Wed 28 — run your tier-1 config (L2) on `dev`**; P3 runs L0 and L3, P2 runs L1 and L4. Then, once all three have pushed, `make score`, `make table`.
7. **Thu 29 — mid-report.** `results/summary_dev.md` is your table. Write it to `docs/MID_REPORT.md` (checked by `make progress`): setup (1 para), the 5-row ladder table with VSR and
   constraint accuracy per type, 3–5 concrete failure examples (read the raw `final_text`, do not guess), what you expect next.
   Include the honest caveats from `PLAN.md` §13. Submit Fri 30.
8. **After 30 Oct.** Integrate teammates' PRs daily; keep `main` green. Run the tier-2/3 configs you own. On **Sun 8 Nov declare
   code freeze**. Mon 9–Thu 12: `make score && make table SPLIT=test` on a *clean clone of main* — those are the report's numbers.
9. **Tue 17 / Wed 18 — the sealed set, once:** `harness --split sealed` for the headline configs only (`L0 L4 L8` + the best ablation).
   Report it as a held-out confirmation, next to (not instead of) the `test` numbers.

## Done criteria
`make test` green on main · every config in `assignments.json` has results on `dev` and `test` for the frozen dataset hash ·
`results/summary_test_compare.csv` exists with Holm-adjusted p · each of H1–H7 in `PLAN.md` §7 has a one-line verdict (true / false / inconclusive).

## Decisions you own (decide, tell the others, move on)
- If dense retrieval does not beat BM25 on P3's `retrieval_eval` (Recall@5), change the `retriever` default in `config.py` to
  `bm25` and rename `F-BM25` → `F-DENSE` (one PR, tell everyone, rerun affected configs).
- If compute is short: cut in the order of `PLAN.md` §9. Never cut the things listed there as never-cut.

## Starter prompt for your agent
> You are helping the team lead of the ClaimCheck project. Read `PLAN.md` and `TASKS/P1_integrator.md` in this repo. You may edit
> only the files P1 owns (listed in the brief). Never change schemas or flag names without telling me. Never fabricate results or
> column names. Run `make test` before proposing any commit. Start with task 1 in the brief and report back before moving on.
