# Status (each owner appends 3 lines every evening; newest on top; lead reads all before sleeping)

Format:  `YYYY-MM-DD  P#  done: … | blocked: … | tomorrow: …`
Anything blocked for more than 24 h triggers PLAN.md section 15.2.

**2026-10-25  P3**
- done: Finished task 3. Tested the system on the 6 practice questions with the real model (L1–L4) and read every answer; the rule filter and the attack-review filter work. Improved the claim-checking in verify.py in three rounds (v1, v2, v2.1): wrong "contradict" verdicts went from 3 to 0, opinion and shop-fact claims from 10 to 0, and model calls from 44 to 28. Fixed a bug where a reply missing its closing bracket meant no claims were checked. Everything is in docs/PROMPT_LOG.md. Also noticed the same prompt can give different wording on different Kaggle days, which matters for comparing results.
- blocked: nothing. Notes for the team: (1) the practice question q05 marks the same product as both forbidden and acceptable (fixture issue for Bharadwaj; real attack cases are Charan's); (2) results can vary slightly between Kaggle sessions even with the same code.
- tomorrow: Wait for Charan's real dev data; meanwhile check the remaining prompts (taste, aspects, trade-off) on the practice data and prepare for running L4 on real dev data (due 29 Oct).

**2026-10-24  P3**
- done: Measured model speed on Kaggle (docs/SPEED.md): one model call takes about 1 second, and every reply was valid JSON (0 failures in 61 calls), so the whole study fits in our Kaggle GPU time. Also added an option to save every prompt and model reply to a file so we can read them.
- blocked: nothing
- tomorrow: Run L1–L4 on the small sample data with the real model, read its answers, fix weak prompts and start docs/PROMPT_LOG.md.

**2026-10-23  P3**
- done: Got the real AI model (Qwen 7B) running on a Kaggle GPU; it replied to our test questions in the correct JSON format. Saved the exact library versions everyone must use in results/ENV.txt. Note for the team: on Kaggle, after installing, run `pip uninstall -y torchaudio` or the model will not start.
- blocked: nothing
- tomorrow: Measure how fast the model answers and how often its reply is broken (docs/SPEED.md).

2026-10-22  P1  done: plan, repo scaffold, brief per track | blocked: nothing yet | tomorrow: GitHub repo, protect main, contract freeze at midnight Fri 23

2026-10-24  P2  done: setup, 4 datasets, SCHEMA_NOTES.md | blocked: Amazon_Fashion only 920 listings, need OK to switch category | tomorrow: catalog on the chosen category

