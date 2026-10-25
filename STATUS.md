# Status (each owner appends 3 lines every evening; newest on top; lead reads all before sleeping)

Format:  `YYYY-MM-DD  P#  done: … | blocked: … | tomorrow: …`
Anything blocked for more than 24 h triggers PLAN.md section 15.2.

**2026-10-25  P3**
- done: Tested the system on the 6 practice questions with the real model (L1–L4) and read every answer. The rule filter and the attack-review filter work. Improved the claim-checking prompts in verify.py in two rounds (v1, v2): wrong "contradict" verdicts went from 3 to 0 and opinion claims from 7 to about 1. Wrote everything in docs/PROMPT_LOG.md. Also noticed the same prompt can give different wording on different Kaggle days, which matters for comparing results.
- blocked: nothing. Note for the team: the practice question q05 marks the same product as both forbidden and acceptable (fixture issue for Bharadwaj; real attack cases are Charan's).
- tomorrow: Fix the last claim-extraction bug (the model sometimes leaves out the closing bracket of its reply, so no claims get checked), re-run L4, and finish the prompt log.

**2026-10-24  P3**
- done: Measured model speed on Kaggle (docs/SPEED.md): one model call takes about 1 second, and every reply was valid JSON (0 failures in 61 calls), so the whole study fits in our Kaggle GPU time. Also added an option to save every prompt and model reply to a file so we can read them.
- blocked: nothing
- tomorrow: Run L1–L4 on the small sample data with the real model, read its answers, fix weak prompts and start docs/PROMPT_LOG.md.

**2026-10-23  P3**
- done: Got the real AI model (Qwen 7B) running on a Kaggle GPU; it replied to our test questions in the correct JSON format. Saved the exact library versions everyone must use in results/ENV.txt. Note for the team: on Kaggle, after installing, run `pip uninstall -y torchaudio` or the model will not start.
- blocked: nothing
- tomorrow: Measure how fast the model answers and how often its reply is broken (docs/SPEED.md).

2026-10-22  P1  done: plan, repo scaffold, brief per track | blocked: nothing yet | tomorrow: GitHub repo, protect main, contract freeze at midnight Fri 23
