# Integration playbook (for the lead): checking teammates' work and building on top of it

## 1. Every day (5 minutes)
```bash
git checkout main && git pull
make test                 # must be green
make progress REMOTE=1 BRANCHES=1   # fetches GitHub, then: sync status, milestones vs deadlines (merged / only on the person's branch / not done), who committed what
```
Read the three sections of the report:
1. **Sync** — if it says behind/ahead/dirty, you are not looking at what GitHub has. Fix that first.
2. **Milestones** — DONE / OPEN / OVERDUE per person, with the evidence or what is missing (file, row counts, results complete on *frozen* data).
3. **Who committed what** — a person with 0 commits has not pushed (or their git identity does not match `team.json`). AI/bot identities and cross-track edits are flagged.

`make progress REMOTE=1 REF=origin/p2/work` reads one branch without switching to it; `make progress EXTRA="--owner p2 --as-of 2026-10-29"` narrows it to one person or a date. The same tool runs in CI with `--strict`.

Once a week (and before the mid-submission): `make readme-status` rewrites the Progress and Results blocks of `README.md` from the repo; review the diff and commit it yourself.

## 2. "They say it is done" — the three checks
1. **Is it on GitHub?** The milestone row is DONE only if the evidence is in the checked-out `main`. If it is not: ask for the branch or PR link (`git branch -r`, `git log origin/<branch> --oneline`). Unpushed or unmerged = not done.
2. **Is the evidence real?** Results count only when complete on the frozen dataset (the manifest records the dataset hash; runs made with `--allow-unfrozen` are excluded). Open the brief's sanity checks (`TASKS/`) and do them yourself for one item: e.g. P2's 20 random listings, P3's 20 raw failures.
3. **Did they commit it?** Section 3 shows the committer. At the mid-review (Fri 30 Oct) ask each person to walk you through one of their diffs. Git cannot prove who typed the code; understanding the diff is the check that matters.

## 3. Building on top of their work
- Always branch from an up-to-date `main`: `git pull && git checkout -b p1/<task>`. Never rebase or rewrite someone else's branch.
- Review their PR before merging (`CODEOWNERS` asks the right person); merge only when `make test` and CI are green.
- If their part has not landed you are not blocked: every component has a v0, the fixtures and `MockLLM` work offline, and dev runs may use `--allow-unfrozen` until the freeze (they are excluded from official tables).
- After you merge, pull, rerun `make test`, and rerun what the change invalidates (`PLAN.md` section 15.4).
- A teammate is late or silent for 24 h: `PLAN.md` section 15.2 (reassign, shard, or cut by the agreed order).

## 4. Who commits
Teammates commit and push their own work from their own GitHub accounts. Assistants may draft; they never commit, push or open PRs on someone's behalf (`CONTRIBUTING.md`). Each person sets `git config user.name` and `user.email` once; you record the name fragments and GitHub handles in `team.json` and the handles in `CODEOWNERS`.

## 5. Tonight's setup (lead)
1. Fill `team.json`: Charan and Narsing's `track` (p2 or p3), name fragments exactly as they appear in `git log`, GitHub handles.
2. Fill `CODEOWNERS` with the same handles; turn on "Require review from Code Owners" and "Require status checks" (`ci`) on `main`.
3. Push; confirm the `ci` workflow runs once on GitHub (it has not been run anywhere yet).

## 6. When to merge (the rhythm)
Everyone works on their own `<track>/work` branch. You check at set points, not only at the end:
| When | What you do |
|---|---|
| Every morning | `make progress REMOTE=1 BRANCHES=1`; nudge anyone with a milestone due within 2 days and nothing on their branch |
| A person says a piece is done | Ask for a pull request into `main`; review the diff against their brief; `git fetch && git checkout <their branch>`, `make test`, one sanity check from the brief; merge if green |
| Gates: Fri 23, Tue 27, Wed 28, Thu 29 Oct, Sun 8 Nov | Everything due that day must be merged to main, not only pushed to a branch |
| After each merge | Tell the others to `git fetch && git merge origin/main` into their branches |
A milestone that shows "only on p2/work (not merged)" is progress but not delivery: it is not usable by the others until it is merged.
