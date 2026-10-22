# Prompts for your AI assistant

**How to use.** Open your assistant (Claude Code in the repo folder, or Claude with the files attached). Give it the whole repo and these files:
`README.md`, `PLAN.md`, `CONTRIBUTING.md`, and your own brief in `TASKS/`. Then paste **Prompt A** (below, with your track filled in) and
**read its answer before doing anything else**: that answer is how you check it understood. After that use B to E as needed.

Rules that every prompt repeats, because assistants forget them:
you commit and push yourself · only edit files your track owns · never invent results, column names or URLs · tune only on `dev` · keep function signatures.

Filled-in versions below use the provisional tracks (Bharadwaj = P1, Charan = P2, Narsing = P3). If tracks change, edit the three marked lines.

---

## Prompt A: understand the project before touching anything (paste first)

Charan (P2):
```
You are my assistant on the ClaimCheck group project (LMA course, team Prompt Engineers). I am Charan and I own track P2: Data and labels.
My branch is p2/work. My brief is TASKS/P2_data_labels.md.

Read these files completely, in this order: README.md, PLAN.md, CONTRIBUTING.md, TASKS/P2_data_labels.md. Do not edit, run or install anything yet.

Then answer in this exact structure:
1. The project in 5 lines, in plain words.
2. My track: the files I may edit, the configs I will run, and my deadlines with dates.
3. For each deliverable in my brief: what "done" means, and which file in the repo is the evidence (the lead checks it with milestones.json).
4. The first three things I must do tonight, with the exact commands.
5. Everything in the docs that is marked UNVERIFIED, or that looks unclear, contradictory or impossible. Quote the line and say why.
6. Questions you need answered before starting.

Rules: do not run git commit or git push (I do that myself from my own account). Edit only files my track owns. Never invent results, column names, URLs or numbers. If something is not verified, say so.
```

Narsing (P3):
```
You are my assistant on the ClaimCheck group project (LMA course, team Prompt Engineers). I am Narsing and I own track P3: LLM components.
My branch is p3/work. My brief is TASKS/P3_llm_components.md.

Read these files completely, in this order: README.md, PLAN.md, CONTRIBUTING.md, TASKS/P3_llm_components.md. Do not edit, run or install anything yet.

Then answer in this exact structure:
1. The project in 5 lines, in plain words.
2. My track: the files I may edit, the configs I will run, and my deadlines with dates.
3. For each deliverable in my brief: what "done" means, and which file in the repo is the evidence (the lead checks it with milestones.json).
4. The first three things I must do tonight, with the exact commands.
5. Everything in the docs that is marked UNVERIFIED, or that looks unclear, contradictory or impossible. Quote the line and say why.
6. Questions you need answered before starting.

Rules: do not run git commit or git push (I do that myself from my own account). Edit only files my track owns. Never invent results, column names, URLs or numbers. Tune prompts only on the dev split, never test or sealed. Keep every function signature and the [[TASK:...]] first line of each prompt. If something is not verified, say so.
```

Bharadwaj (P1, lead):
```
You are my assistant on the ClaimCheck group project (LMA course, team Prompt Engineers). I am Bharadwaj, I own track P1 (lead, integrator) and I merge everyone's work.
My branch is p1/work. My brief is TASKS/P1_integrator.md.

Read completely, in this order: README.md, PLAN.md, CONTRIBUTING.md, TASKS/P1_integrator.md, docs/LAUNCH.md, docs/INTEGRATION.md. Do not edit, run or install anything yet.

Then answer in this structure:
1. The project in 5 lines.
2. My track: files I may edit, configs I run, deadlines with dates.
3. For each of my deliverables: what "done" means and the evidence file.
4. What I must do tonight, in order, with commands.
5. For each of the other two tracks: the three things I should check before merging their first pull request.
6. Anything UNVERIFIED, unclear, contradictory or impossible in the docs (quote it).
7. Questions you need answered.

Rules: do not run git commit or git push (I do that myself). Never invent results, column names, URLs or numbers.
```

## Prompt B: do one task from my brief

```
Do task <NUMBER> from my brief (<TASKS file>) and nothing else.
Before you edit anything, tell me which files you will touch and confirm they are all in my track's list.
Keep every function signature and flag name unchanged. Do not change data in data/processed after FROZEN.json exists. Tune only on dev.
When finished: run make test and show me the real output; summarize the diff file by file; list what you could NOT verify and any assumption you made; show the exact commands I should run to check your work myself.
Do not run git commit or git push. I will read the diff and commit myself.
```

## Prompt C: before I commit

```
Review my uncommitted changes (git status and git diff) before I commit.
Check: (1) only files my track owns were touched, (2) no function signature, schema, flag name or metric definition changed, (3) make test passes (run it), (4) no number, label, URL or column name is invented, (5) no data or result file was edited by hand, (6) results files, if any, come from frozen data (manifest has a dataset hash, not "unfrozen").
Then give me: a one-line commit message in the imperative, and my 3 lines for STATUS.md (done, blocked, tomorrow).
Do not run git commit or git push.
```

## Prompt D: something is failing or the plan does not work

```
This is failing: <paste the full error or output>.
Diagnose it from the output. Propose the smallest fix inside my own files.
If the fix needs a change to a shared file (schemas.py, config.py, PLAN.md, a function signature, a metric), or if the plan itself cannot work, STOP: do not make the change. Instead write (a) a 3-line message I can send the lead and (b) the one-line entry for docs/DECISIONS.md (date, what changed, why, who decides, what must be rerun). See PLAN.md section 15.
Never invent results to get around a failure.
```

## Prompt E: every morning, stay in step with main

```
Help me bring my branch up to date: run git fetch origin, then git merge origin/main into my branch (merge, not rebase). If there are conflicts, show me each one and explain both sides. Never discard the other person's work and never resolve a conflict in a file I do not own without telling me. Then run make test.
Do not run git push; I will.
```

---

## For the lead only

Review a teammate's pull request against their brief:
```
Review this pull request from <name> (track <P2/P3>) against their brief (TASKS/<file>) and PLAN.md. I will paste the diff / branch name.
Check: only files they own were touched; signatures and schemas unchanged; make test passes on their branch (git fetch, git checkout, make test); the deliverables the brief names for this piece exist and meet its sanity checks; any results come from frozen data; nothing invented. Give me: merge / do not merge, the reasons, and 3 questions to ask them to confirm they understand their own diff.
Do not merge or push anything.
```

Daily check (run in the terminal, no assistant needed): `git pull && make progress REMOTE=1 BRANCHES=1`.
