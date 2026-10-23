# Status (each owner appends 3 lines every evening; newest on top; lead reads all before sleeping)

Format:  `YYYY-MM-DD  P#  done: … | blocked: … | tomorrow: …`
Anything blocked for more than 24 h triggers PLAN.md section 15.2.

2026-10-24  P3  done: measured model speed on Kaggle (docs/SPEED.md): one model call takes about 1 second, and every reply was valid JSON (0 failures in 61 calls), so the whole study fits in our Kaggle GPU time; also added an option to save every prompt and model reply to a file so we can read them | blocked: nothing | tomorrow: run L1–L4 on the small sample data with the real model, read its answers, fix weak prompts and start docs/PROMPT_LOG.md
2026-10-23  P3  done: got the real AI model (Qwen 7B) running on a Kaggle GPU and it replied to our test questions in the correct JSON format; saved the exact library versions everyone must use in results/ENV.txt; note for the team: on Kaggle, after installing, run `pip uninstall -y torchaudio` or the model will not start | blocked: nothing | tomorrow: measure how fast the model answers and how often its reply is broken (docs/SPEED.md)
2026-10-22  P1  done: plan, repo scaffold, brief per track | blocked: nothing yet | tomorrow: GitHub repo, protect main, contract freeze at midnight Fri 23
