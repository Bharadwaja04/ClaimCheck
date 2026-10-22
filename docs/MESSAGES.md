# Messages to copy

## 1. Ask for GitHub details
> Hi! We start the project tonight. Can you send me (1) your GitHub username, (2) the email on your GitHub account, and (3) confirm you have a Kaggle account with phone verification (for the free GPU)? I'll add you to the repo and send the link in a few minutes.

## 2. Launch message (one per person, fill the <>)
> The repo is ready: <link>. You are on **<p2/p3>**: <Data / AI parts>. Your branch is **<p2/work>**: work and push there every day.
> 1. Read `docs/TEAMMATE_README.md` (2 minutes; I also sent it to you separately). The repo's own `README.md` is the project description.
> 2. Follow "Your first 30 minutes" in it: clone, switch to your branch, set your git name and email, run `make test` and `make demo`.
> 3. Open your file in `TASKS/`. Give your AI assistant the repo and the files named in `docs/PROMPTS.md`, paste **Prompt A**, read its answer, and tell me anything it says is unclear. Then start task 1. Reply here when setup works.
> Rules: you commit and push yourself from your own account (your AI helper can write code, you read it and run the tests first). Push daily. Add 3 lines to `STATUS.md` every evening. If something breaks, tell me within an hour.
> First deadline: Fri 23 Oct, midnight (setup works and your first job is done). Hand-in is Fri 30 Oct.

## 3. Nudge when a milestone is due and nothing is on their branch
> Quick check: `<milestone>` was due <date> and I can't see it on GitHub yet. Is it pushed? If you're stuck, tell me what is blocking and we'll adjust the plan (that's fine, I'd rather know today).

## 4. Ask for a pull request
> Looks like `<piece>` is finished on your branch. Please open a pull request into `main` (what changed + which result it should move). I'll review it today and merge if the tests pass.

## 5. After you merge
> I merged `<piece>` into `main`. Please run `git fetch origin && git merge origin/main` on your branch before you continue.
