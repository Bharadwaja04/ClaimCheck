# Launch checklist (lead, about 30 minutes, before anyone starts)

Goal: teammates receive a repo that already works, with their own branch waiting, and only have to clone, read `docs/TEAMMATE_README.md` (you also send it by WhatsApp) and paste their prompt into their assistant (`docs/PROMPTS.md`).

## 1. Ask for what you need (2 minutes)
Send message 1 from `docs/MESSAGES.md` to Charan and Narsing. You need each person's **GitHub username** and the **email on their GitHub account**, and each needs a Kaggle account (phone-verified, for the free GPU).

## 2. Prepare the repo on your computer
1. Unzip `claimcheck-repo.tar.gz`; open a terminal in the `claimcheck` folder.
2. Make sure `git config user.name` and `git config user.email` are yours (the first commit is made as you).
3. `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && make test` (63 tests should pass).

## 3. Fill in the people (before the first commit)
`team.json` already has Charan (`CharanTeja2232`, provisionally P2) and Narsing (`narsing64`, provisionally P3). Set your own handle and confirm or swap the two tracks in one command, which updates `team.json` and `CODEOWNERS` together:
```bash
python3 scripts/set_team.py --p1 YOUR_GITHUB_HANDLE --p2 CharanTeja2232 --p3 narsing64
```
Swap later (before launch) by exchanging `--p2` and `--p3`. Who is P2 (data and labels) and who is P3 (AI parts)? P3 needs a GPU session tonight (Kaggle); P2 does a lot of downloading and then the hand labelling. Write the decision in `docs/DECISIONS.md`.

## 4. Create the GitHub repo
New repository on GitHub, **private**, named `claimcheck`, **empty** (no README, no .gitignore). Settings, Collaborators: add the two teammates (they must accept the email invite).

## 5. Run the launch script (does the first commit, push and the three branches)
```bash
scripts/launch.sh git@github.com:YOUR-USER/claimcheck.git     # or the https URL
```
It runs the tests, commits as you, pushes `main`, and creates and pushes `p1/work`, `p2/work`, `p3/work`. It leaves you on `p1/work`.

## 6. Protect `main` on GitHub (Settings, Branches, Add rule, pattern `main`)
- Require a pull request before merging, with 1 approval
- Require review from Code Owners
- Require status checks to pass: select **`test`** (it appears after the first CI run; open the Actions tab to see it run)
- Block force pushes
Do **not** protect `p1/work`, `p2/work`, `p3/work`: people push there freely.

## 7. Check it works as a teammate would see it
Clone the repo into a second folder, `git checkout p2/work`, run `make test && make demo`. Open the Actions tab: the `ci` run should be green. If it is red, read the log and fix before sending anything.

## 8. Send the launch message
Message 2 from `docs/MESSAGES.md` to each person, with the repo link and their branch. What they need is only: the link, their branch name, "read `docs/TEAMMATE_README.md`, then your file in `TASKS/`", plus the prompts from `docs/PROMPTS.md` (send Prompt A for their track). Everything else is in the repo.

## 9. Tonight
When both say setup works, run `make progress REMOTE=1 BRANCHES=1` and check the CI is green on `main`. Then do your own first task (`TASKS/P1_integrator.md`). Fri 23 midnight is the contract freeze.
