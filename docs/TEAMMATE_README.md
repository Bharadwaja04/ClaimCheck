# ClaimCheck — read this first (2 minutes)
*(This is the team's start-here note. The project README for readers is `README.md`.)*

## What are we making?
A shopping helper. You tell it what you want ("a red cotton hoodie under $40") and it suggests products.
Most AI helpers get this wrong: they go over budget, and they say things like "runs true to size" with no proof.
Ours checks the budget with plain code, only repeats what real customer reviews back up, and says "I'm not sure"
or asks a question when it doesn't know.

## What are we proving?
Not just "it works". We build it in small pieces and measure what each piece really adds. We make 21 versions of the
helper, from "plain AI, nothing added" up to "everything added", and test all of them on the same questions.
At the end we can say: this piece helped by this much, that one didn't help.

## Three jobs
| Job | In one line |
|---|---|
| **Job 1: Lead** | Keeps the main code together, runs the tests, merges everyone's work, makes the final tables |
| **Job 2: Data** | Gets the shopping data, builds the questions we test on, and checks answers by hand |
| **Job 3: AI parts** | Makes the AI pieces (review search, fact check, ...) work with the real model and improves them |

**Separately, each of you also runs a share of the 21 versions of the helper** (the tests). Narsing runs the plain base version (L0), Charan runs base plus the search tool (L1), Bharadwaj runs base plus search plus the budget/colour filter (L2), and so on up the ladder. Your exact list: `python -m claimcheck.assign p2` (or p1, p3), or open `assignments.json`. Nobody can run an official test before the data is locked on Tue 27 Oct, so until then everyone does their build job above.

Bharadwaj is Job 1. Charan and Narsing take Jobs 2 and 3: Bharadwaj tells you which. Your full instructions are in the `TASKS` folder.

## Dates
- **Fri 23 Oct**: everyone's setup works
- **Tue 27 Oct**: the data is locked (nobody changes it after this)
- **Fri 30 Oct**: first hand-in. The system works and we have first numbers
- **Sun 8 Nov**: the code is locked
- **Thu 19 Nov**: final hand-in

## How we work together
- **You have your own branch** (your own copy of the project): `p1/work`, `p2/work` or `p3/work`. Work and push there. Nobody else's changes get mixed in.
- **Push every day.** If it isn't pushed to GitHub, it doesn't exist for the team.
- **When a piece is finished, open a pull request** (a request to add your work to the main copy). Bharadwaj checks it and adds it.
- **You commit and push yourself, from your own account.** Your AI helper can write code, but you read it, run the tests, then commit.
- **Every evening add 3 lines to `STATUS.md`**: what you did, what is stuck, what is next.
- **Something breaks or you are stuck?** Say so in the chat within an hour. Changing the plan is fine; surprises at the end are not.

## Your first 30 minutes
1. `git clone <the repo link>` and `cd claimcheck`
2. Switch to your branch: `git checkout p2/work` (use your own)
3. Tell git who you are: `git config user.name "Your Name"` and `git config user.email "the email on your GitHub account"`
4. Set up and test: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`, then `make test` and `make demo`. (The demo uses a tiny made-up example, so its numbers mean nothing yet.)
5. If both pass, setup is done. Tell the chat, open your file in `TASKS`, and start task 1.

## Your AI helper
Use the ready-made prompts in `docs/PROMPTS.md`. Give your assistant the repo folder plus `README.md`, `PLAN.md`, `CONTRIBUTING.md` and your file in `TASKS/`, then paste **Prompt A** first and read its answer before doing anything else.

## What "done" means
Pushed to GitHub, and the check agrees. Bharadwaj runs a check (`make progress`) that looks at what is really in the repo against the dates above.

## Where to read more
`TASKS/` is your job. `PLAN.md` is the full plan (long, use it as a reference, not a story). `docs/TECHNICAL.md` is the technical readme.

The Kaggle link to the data goes in the project `README.md` (Job 2 adds it once the data is locked).
