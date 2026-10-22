# Working together without stepping on each other

Three people (and three agents) write to one repo. These rules are what make the final merge boring.

## When something breaks
Follow `PLAN.md` section 15: say it in chat within an hour, log one line in `docs/DECISIONS.md`, get all three approvals if a shared contract moves, edit `PLAN.md` in the same PR, rerun only what the change invalidates. Append 3 lines to `STATUS.md` every evening.

## Who commits (teammates, from their own accounts)
Commits and pushes are made by the person who owns the work. An assistant can draft code or text, but the owner reads the diff,
runs `make test`, commits under their own git identity (`git config user.name` / `user.email` = their GitHub account) and pushes.
No assistant commits, pushes or opens PRs on someone's behalf. `make progress` lists commits per person and flags AI/bot
identities; CI fails the build if one appears. An AI co-author trailer is allowed as disclosure; the human is still the committer.

## Branches and PRs
- `main` is protected: **no direct pushes, no force-push**. It must always pass `make test` (CI job `test`).
- **Everyone has one home branch: `p1/work`, `p2/work`, `p3/work`** (created by `scripts/launch.sh`). Push to it as often as you like; it is not
  protected and needs no review. Small side-tasks may branch off it (`p2/work-labels`), but the home branch is where the lead looks.
- **Stay close to main:** every morning `git fetch origin && git merge origin/main` into your branch (merge, do not rebase) so it never drifts.
- **Merge into main through a pull request when a piece is finished**, and always at the gates (Fri 23, Tue 27, Wed 28, Thu 29 Oct, then every 2-3 days).
  Do not save everything for the last week: a 600-line PR the night before a deadline is how projects fail.
- A PR needs: `make test` green · the owner of the touched files (see `CODEOWNERS`) as reviewer · a description of *what changed and which behaviour or metric it should move*.
- The lead (P1) merges, after checking the PR against the brief and `make progress`. If the lead is unreachable for >12 h and the PR is green and reviewed, any other owner may merge.
- Results files are one file per owner per config, so merges of results never conflict.

## Who may edit what
`CODEOWNERS` encodes it. Shared contracts — `schemas.py`, flag names in `config.py`, public function signatures, metric
definitions in `PLAN.md` §6 — need **all three** approvals. Everything else: its owner.

## Data (the part that breaks teams)
- **Small, frozen artefacts are committed:** `queries.jsonl`, `personas.jsonl`, `overlay_*.jsonl`, `FROZEN.json`, `fit_claim_eval.jsonl`
  (if < ~20 MB), everything in `labels/`.
- **Big files are not:** `listings.jsonl` / `reviews.jsonl` go in a **Kaggle Dataset** owned by P2 and shared with the team;
  the slug goes in `README.md`. They are git-ignored.
- After `data_scripts/07_freeze.py`, `data/processed/` is **read-only**. The harness compares file hashes to `FROZEN.json` and
  refuses to run on anything else. A data change = new freeze + rerun of everything affected + a message to all three.

## Results
- Every run writes `results/<split>/<config>/<owner>.jsonl` and `<owner>.manifest.json`. One file per owner per config ⇒ **no merge
  conflicts, ever**. Commit and push them often (small text files). Do not hand-edit them.
- Make sure all three use the **same** model, quantisation and vLLM version (`results/ENV.txt`). Mixed environments silently
  break the paired comparisons.
- The lead runs `make score` and `make table` on a clean checkout of `main` to produce every number that goes in the report.
  Numbers produced anywhere else are drafts.
- `--allow-unfrozen` runs are for development and are excluded from the official tables automatically.

## Using AI agents safely
Give your agent your `TASKS/` brief and `PLAN.md`. Review what it produced before pushing. Agents are good at filling in a
component behind a fixed signature and bad at noticing they changed a shared contract. `make test` plus the CODEOWNERS review
is the safety net; do not skip either because "the agent said it works".

## Commit hygiene
Imperative present tense, one logical change per commit. Never commit credentials, API keys, Kaggle tokens, or raw dataset files.
