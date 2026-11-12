# Status (each owner appends 3 lines every evening; newest on top; lead reads all before sleeping)

Format:  `YYYY-MM-DD  P#  done: … | blocked: … | tomorrow: …`
Anything blocked for more than 24 h triggers PLAN.md section 15.2.

**2026-11-12  P3**
- done: Test runs of L0, L3, S-M and S-O: 171 of 171 questions each, no errors, frozen data, code 4b5dc29, dense retriever. They do not check claims, so the claim-filter fix does not change them (logged by the lead in DECISIONS.md). Reviewed the merged claim-filter fix v2.6 (verify.py and the judge): all 198 tests pass, and on 819 saved dev claims it changes 20, all correctly (listing restatements such as "It is a white skirt." now count as shop facts). One small gap to report as a limitation: a size complaint like "The size is too small." is also sorted as a shop fact.
- blocked: nothing. L6, F-C, F-A and F-M had already run on test on 4b5dc29 before the freeze message; those results are set aside, not used, and the four are rerun on the freeze commit 73b5eff.
- tomorrow: Finish L6, F-C, F-A and F-M on 73b5eff and open one PR per config (deadline Friday night).

**2026-11-11  P3**
- done: My PR #19 is merged (verifier and judge v2.5, working aspects, clarify, taste, trade-off). Compared the two review retrievers on Charan's 114 retrieval labels (docs/RETRIEVAL_EVAL.md): dense finds more of the relevant reviews than BM25 (Recall@5 0.53 against 0.38, Recall@10 0.84 against 0.48, MRR 0.90 against 0.82). Proposal: keep dense as the default.
- blocked: test runs wait for Bharadwaj's go and the retriever choice; his 4 decisions from 5 Nov are not written down yet.
- tomorrow: Run my 8 configs on the test split once he says go (due 12 Nov).

**2026-11-05  P3**
- done: Tested the numbers for the "majority of reviews" rule on Kaggle, on the 200 fit labels and the official L4 dev claims. Proposal: at least 2 reviews mention the claim, at least 60% agree, 5 reviews per claim. Recomputed on the saved L4 claims, right actions go from 48 to 51 of 68 and wrong abstentions from 13 to 11; it also finds fewer true contradictions on the fit labels (details in docs/PROMPT_LOG.md). This is not a rerun yet. Then wrote verifier and judge v2.5 (not yet checked on Kaggle): the verdict now comes from counting what each review says, shop facts from the listing are checked in code, and more request and sales wording is filtered out. Recomputed from saved answers, L4's right actions would go from 48 to 57 of 68, but 7 of the newly recommended answers would have no checked claim left, which the team should decide on. In the judge, the code check clears 6 of the 13 flagged L4 answers, all read by hand. The first Kaggle run of v2.5 showed a bug of mine: about a quarter of the model's replies came in a different shape and were read as "no review mentions it". Fixed and rerun (development run, not official): L4 right actions 48 to 57 of 68, wrong abstentions 13 to 5, VSR 37 to 43 of 68 (not significant, p = 0.31). All of the net VSR gain comes from answers with no checked claim (7 to 15 successes; all others 30 to 28), and answers with a flagged claim did not improve (28% to 30%). The team should decide whether a recommendation with no checked claim counts as a success.
- also done: First real-model check of the components. Aspects were fake: the model copied its prompt's example, "fit -0.6 (4 mentions)", on 36 of 38 products, so aspects must not be used in any run until fixed. Clarify wrongly asked on 11 of 63 requests that name a product. Taste missed the gym and everyday occasions. Trade-off notes got comparisons backwards. Rewrote aspects (the model now counts), clarify (no model call when a product is named), taste, and trade-off (written by code, no model). Re-checked on Kaggle: aspects are now real (37 of 38 products differ, correlation with star rating 0.56), and clarify asks on all 5 vague requests and on none of the other 63. Aspect scores are rough: two samples of 15 reviews of the same product differ by 0.31 on average. Whether these parts raise VSR needs the L5 to L8 runs.
- also done: Ran the whole system together for the first time (L6 and F-C on dev, development run): no crashes, and clarify and trade-off work. But L6 scores lower than L4: VSR 32 against 43 of 68 (4 better, 15 worse), and it did not raise taste accuracy. The cause is not known; Bharadwaj's L5 run would separate aspects from taste.
- blocked: the numbers need the team's OK. The abstain policy question is open with Bharadwaj (11 wrong abstentions remain). Retrieval comparison waits for retrieval_labels.jsonl from Charan. My numbers (due 2 Nov) and components (due 1 Nov) are late.
- tomorrow: Agree the abstain rule and the v2.5 numbers with the team, then open the PR; finish aspects, taste/clarifying question, occasion and trade-off before the 8 Nov code freeze.

**2026-10-30  P1**
- done: Official L2 run (base model + search tool + constraint filter) on the frozen dev data: 68 of 68 questions, no crashes. Merged PR #8 (Narsing), PR #9 (Charan: frozen data) and PR #17 (Charan: L1 and L4 dev results, same frozen hash, code ef26c9d). Scored all five runs with the claim judge on Kaggle and built the first full table. Main results: the constraint filter fixes constraints (violation-free answers 53% to 100%); claim checking raises VSR from 32% to 54% (18 questions better, 3 worse, Holm p = 0.006) but over-abstains (right action 90% to 71%). Wrote docs/MID_REPORT.md. Logged the review-majority rule for claims in DECISIONS.md (applies after the mid-submission).
- blocked: nothing for the mid-submission. Charan's 60 claim labels are still not in, so the judge is not yet checked against humans.
- tomorrow: look at the L4 over-abstaining with Narsing (price claims marked "insufficient", review-majority rule), then L5 and L8 and the other configs I own.

**2026-10-28  P3**
- done: Official L0 + L3 results on the frozen dev data are committed (68 of 68 questions each, no errors). Made a small fix to the claim sorter (v2.4) and checked v2.3 + v2.4 on Kaggle: with checking (L4) 30% of answers still have a claim the judge doesn't accept, against 70% without checking (L3); L4 abstains on 22 of 68 questions (was 25), no crashes. Opened PR #8 (p3/work → main) with all of this.
- blocked: L4 failures can't be read until Charan's official L4 results are pushed. PR #8 is waiting for Bharadwaj to merge it before that run.
- tomorrow: Read 20 L4 failures and send a note to Bharadwaj; start on aspects, taste and trade-off (due 1 Nov).

**2026-10-27  P3**
- done: Tested the AI parts on Charan's real dev data for the first time (68 questions, L3 and L4): no crashes, about 1.1 s per model call, and the claim checker roughly halves answers with unproven sentences (judge: 87% → 48%). Verifier sanity check on the ModCloth/RTR fit labels (task 5): 75% right on "fits" and 83% on "doesn't fit" (balanced 79%; chance would be 50%). Fixed what the real data showed in three rounds (v2.2 prompts, then v2.3 code that sorts claims): the judge no longer fails brand/material lines copied from the listing, and opinions and shop facts no longer get checked against reviews. Prepared the Kaggle notebook for my official L0 + L3 runs on the frozen data. In the evening I ran my official L0 and L3 on the frozen dev data (68 questions each, frozen data, commit f64404b) and added them to results/dev. Both finished every question with no errors. The plain model (L0) chose the right action 78% of the time and L3 90%. When L0 recommended something, only 22 of 40 picks fit the shopper's rules; L3's picks all fit (41 of 41). L3's misses are all things it isn't built to do: the 5 vague questions needed a clarifying question, and the 2 "reviewers disagree on fit" traps needed the claim checker. The final success score (VSR) is still to come, because the judge scoring step hasn't run on these yet. Small fix to the claim sorter (v2.4): a claim like "fits true to size and is made of 100% polyester" used to be skipped as a shop fact because of the percentage; now its fit part gets checked against reviews. Only 2 of the 648 saved claims change, and neither changes an L4 decision; all tests pass.
- blocked: nothing. For the team: "reviewers disagree means contradict" makes many true fit claims fail on real products (also seen in the fit-label check); worth deciding together.
- tomorrow: Run the judge scoring on L0 + L3 (or leave it to the lead's scoring pass if that's the plan); read 20 failures and send the notes to Bharadwaj; confirm v2.3 + v2.4 on Kaggle (dev_check L4) and tell Charan to run his official L4 only on the commit that has v2.4.

2026-10-27  P2  done: rebuilt 02, 04–06 after the category fix; hand check rounds 3–5 passed (fixed an injection case with no in-budget alternative, narrowed cozy-neutral) | blocked: freeze go from P1 (Wed 28 noon) | tomorrow: freeze (07), new Kaggle version with FROZEN.json, slug in README, start L1 + L4 on dev

**2026-10-26  P3**
- done: Opened the pull request p3/work → main (tasks 1–3). Re-checked all my earlier numbers and corrected four counts in the prompt log (conclusions unchanged). Found that the judge (score_claims.py) was reusing the verifier's claim list and would have skipped claims like "has excellent reviews", which would have made the configs without verification look better than they are. Gave the judge its own claim list and fixed a crash, then tested it with the real model: it now flags L3's unchecked claims (3 of 5 answers) while L4's checked answers pass (1 borderline flag). About 3% of its verdicts looked wrong; details in docs/PROMPT_LOG.md.
- blocked: waiting for the real data freeze (Charan) and for my PR and Bharadwaj's run-assignment change to be merged.
- tomorrow: Fix the clarifying-question check (taste.py, on Bharadwaj's list) on the practice data; when the data is frozen, re-check speed and prompts on real dev and prepare my 30 Oct runs.

2026-10-26  P1  done: reviewed P2/P3 branches; chose Clothing_Shoes_and_Jewelry; fixed price-parser bug (23% of constraint queries), dress-shirt categories, kids' item filter helper; real-data dry run with the mock model works (L2 constraint accuracy 100%); data profile + title check tools | blocked: Charan's rebuild (02, 04 to 07) and freeze, Narsing's PR to merge | tomorrow: merge PRs, review rebuilt data with data_profile.py, prepare Kaggle run for L2 (Wed 28 Oct)

2026-10-26  P2  done: 04–06 on the CSJ catalog (267 questions); hand check in 2 rounds, fixed 05 conflicting + 06 persona rules, dropped minimal-dark (docs/HANDCHECK.md) | blocked: P1 OK on 3 archetypes and on the "dress shirt → dress" category issue | tomorrow: freeze (07), Kaggle upload, slug in README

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

