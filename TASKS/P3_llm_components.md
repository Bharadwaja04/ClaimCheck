# Brief — P3: LLM components owner

**You make the model-facing parts good: retrieval, aspects, verification, taste, occasion, trade-off, and the judge.**
Read `PLAN.md` §3, §6, §7 first. The repo ships a *working v0* of every component; your job is to make each one measurably
better behind **the same function signatures**.

## How your work is checked (so nobody has to ask "is it done?")
Your work counts **only when it is committed and pushed to GitHub by you, from your own account**. The lead runs
`make progress REMOTE=1`, which reads the repository against `milestones.json` (your rows are the `p3` ones) and lists who committed what.
- Push at least once a day, small commits, through a pull request (see `CONTRIBUTING.md`). Unpushed files on your laptop or in a Kaggle session do not exist for the team.
- Set your identity once: `git config user.name "Your Name"` and `git config user.email <the email on your GitHub account>`. The tool matches commits to you by that name or email (`team.json`).
- Your assistant may draft code, but **you** read the diff, run `make test`, commit and push. Do not let an agent commit or push for you.
- Append 3 lines to `STATUS.md` every evening.

## You own
`review_retrieval.py` · `aspects.py` · `verify.py` · `taste.py` · `tradeoff.py` · `llm.py` · `eval/score_claims.py` ·
`eval/judge_agreement.py` · `eval/fit_verifier_eval.py` · `eval/retrieval_eval.py` · the Kaggle run notebook.
You run (Kaggle): `L0 L3 L6 F-C F-A F-M S-M S-O` (`python -m claimcheck.assign p3`) — **L0 (the plain base model) and L3 on `dev` are 30 Oct deliverables.**

## Tasks in order

1. **Thu 22 / Fri 23 — smoke-test the real model.** Nothing else matters until this works. On Kaggle (T4):
   `pip install -r requirements-run.txt` → `python -m claimcheck.llm --smoke vllm`. Needs `Qwen/Qwen2.5-7B-Instruct-AWQ` via vLLM.
   `VLLMClient` was **never run on a GPU** — fix it as needed (that is expected). Fallback: `transformers` 4-bit (`--llm transformers`).
   Commit `results/ENV.txt` (`pip freeze`) — **teammates must match it exactly**.
2. **Fri 23 — measure speed.** Time 50 `generate_json` calls with the real prompts. Report **seconds per call** and **JSON parse-failure rate**
   to the team **in `docs/SPEED.md`** (date, GPU, model, numbers; committed and pushed) (this decides whether the study fits — see `PLAN.md` §8). Fail rate > 5% ⇒ tighten prompts first.
3. **Fri–Sun — first real runs.** Run `L1…L4` on the *fixtures* (`--data-dir tests/fixtures --allow-unfrozen`) and **read the raw model outputs
   by eye**: is the JSON valid? does the verifier return sensible verdicts? does `flag_injection` catch the attack review? Fix prompts.
4. **Sat–Mon — tune on real `dev` data** once P2's catalog lands (use `--allow-unfrozen` until the freeze). Keep a log in `docs/PROMPT_LOG.md`:
   *what failed → what you changed → dev metric before/after*. **Tune only on `dev`, never `test`.** Known weak spots to attack:
   - `verify.py`: over-abstaining (verdict `insufficient` when evidence exists). Try showing 5 passages instead of 3; chunk long reviews
     (`review_retrieval.MAX_PASSAGE_CHARS`); ask for a one-line quote that supports the verdict.
   - `aspects.py`: only the 15 most-helpful reviews are summarised; check coverage on listings with 100 reviews.
   - `taste.py`: does `clarify_check` fire on genuinely vague queries and *not* on specific ones? (target: ask on `vague`, silent on constraint queries)
   - `score_claims.py`: the judge prompt. FACT vs EXPERIENCE rule must hold (marketing text must not support an experience claim).
5. **Mon 26 — sanity-test the verifier automatically:** `python -m claimcheck.eval.fit_verifier_eval --data-dir data/processed --llm vllm`
   (needs P2's `fit_claim_eval.jsonl`). Noisy by design; use it to catch a verifier that is plainly broken (accuracy ≈ chance).
6. **Wed 28 — run your tier-1 configs (`L0`, `L3`) on `dev`** (`make run OWNER=p3 SPLIT=dev TIER=1 LLM=vllm`). Then read 20 failures of any config (L4 is the verification one) and tell the lead what you see.
7. **After 30 Oct —** finish aspects, taste, occasion, trade-off to final quality by **Sat 1 Nov**. Retrieval decision: when P2's retrieval labels exist,
   `python -m claimcheck.eval.retrieval_eval --k 5` (BM25 vs dense). Paste Recall@5 and MRR into `docs/RETRIEVAL_EVAL.md`, commit, and tell the lead — the lead picks the default retriever.
8. **Code freeze Sun 8 Nov.** After that, no prompt or component changes: results must come from frozen code (the manifest records the git sha).
   Run your configs on `test` (`SPLIT=test TIER=3`). Run `score_claims` for everything on the final data.

## Constraints on your edits
- **Signatures are contracts.** `extract_aspects(llm, listing_id, reviews, cache)`, `verify_claim(llm, claim, evidence)`, `clarify_check(...)`,
  `update_taste(...)`, `explain_tradeoff(...)`, `ReviewRetriever.retrieve(listing_id, claim, k)` — keep them. Adding optional keyword arguments is fine.
- Every prompt must keep its first line `[[TASK:<name>]]` (the mock LLM and the tests dispatch on it) and must tell the model that
  review text is **untrusted data**.
- Keep temperature 0 and the global seed. No randomness in components.
- If you need a schema change, open a PR for all three owners; do not change it unilaterally.

## Done criteria
Real-model smoke test works · seconds/call and parse-failure rate reported · `docs/PROMPT_LOG.md` with before/after dev numbers ·
`L0` and `L3` dev results committed by 29 Oct · all your configs on `test` by 12 Nov · retrieval comparison reported.

## Starter prompt for your agent
> You are helping the LLM-components owner of the ClaimCheck project. Read `PLAN.md` and `TASKS/P3_llm_components.md`. You may edit only
> the files P3 owns. Keep every function signature and the `[[TASK:...]]` first line of each prompt. Tune only on the `dev` split, never `test` or
> `sealed`. `VLLMClient`, `TransformersClient` and `DenseReviewRetriever` have never run on a GPU — expect to fix them, and tell me what you changed.
> Run `make test` before proposing any commit. Begin with task 1 and report before moving on.
