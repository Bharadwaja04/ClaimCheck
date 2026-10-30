# ClaimCheck AI: mid-submission report

Team: Prompt Engineers (Bharadwaj, Charan, Narsing). LMA Group Project 2026.
Code and results: https://github.com/Bharadwaja04/claimcheck
Date: 30 October 2026. All numbers below are on the **development split** (68 questions). They are early numbers, not final results.

## 1. What we are building

ClaimCheck is a shopping assistant for clothing. A shopper asks for something ("a black pants below $30"), and the
assistant picks one product and explains why. We want two things: the answer must keep the shopper's hard limits (price,
brand, colour, material, category), and every statement in the answer must be backed by the product page or by real
customer reviews.

We do not train a model. We use one open model, Qwen2.5-7B-Instruct (4-bit), served with vLLM on a Kaggle T4 GPU.
Everything else is plain code around it. The study compares 21 configurations of the same pipeline, each one a different
mix of parts, to find out which parts help and by how much.

The parts, in the order we add them:

1. **Plain model.** The model sees a fixed list of 8 candidate products and picks one.
2. **Plus search tool.** The model writes its own search query.
3. **Plus constraint filter.** Plain code removes every product that breaks a hard limit before the model sees it. If nothing is left, the system says it cannot help.
4. **Plus review evidence.** Customer review excerpts are shown to the model.
5. **Plus claim checking.** Each claim in the answer is checked against the reviews, and only supported claims are kept.

Later parts (aspect summaries, taste memory, clarifying questions, trade-off note) are still being built and are not in this report.

## 2. Data and setup

- Data: Amazon Reviews 2023, category Clothing, Shoes and Jewelry. The catalog has 4,000 adult everyday-clothing products and 165,852 reviews. Kids' items, sleepwear, swimwear, underwear and costumes are left out.
- Questions: 267 in total, split into development (68), test (171) and sealed (28). This report uses only the development split. The test and sealed splits have not been opened.
- The data was frozen on 27 Oct (fingerprint 1864cbd28f01c87d). Every run below used the same frozen data.
- Question types in the development split: 49 constraint questions (some cannot be satisfied, so the right answer is to say so), 8 taste questions, 6 adversarial questions, 5 vague questions (the right answer is to ask a question).
- Main metric: **Verified Success Rate (VSR)**. A question counts as a success only if the system finished, took the right action (recommend, say it cannot help, or ask a question), met every constraint, and made no claim that the judge marked unsupported or contradicted.
- The claim judge is the same Qwen model at temperature 0. It is not a person, so its mistakes are part of the numbers (see section 5).

## 3. Results on the development split

| Configuration | Questions run | VSR | Right action | Constraint-violation-free | Answers with an unsupported claim |
|---|---|---|---|---|---|
| Plain model | 68 | 14.7% (10/68) | 77.9% | 52.7% | 69.7% (46 of 66) |
| Plus search tool | 68 | 25.0% (17/68) | 76.5% | 60.0% | 61.2% (41 of 67) |
| Plus constraint filter | 68 | 26.5% (18/68) | 89.7% | 100% | 80.0% (48 of 60) |
| Plus review evidence | 68 | 32.4% (22/68) | 89.7% | 100% | 70.0% (42 of 60) |
| Plus claim checking | 68 | 54.4% (37/68) | 70.6% | 100% | 27.7% (13 of 47) |

All five runs finished 68 of 68 questions with no errors, on the same frozen data. The last column is counted over
answers where the system recommended a product.

Constraint accuracy by type (over answers that recommended a product):

| Configuration | Price | Brand | Category | Colour | Material |
|---|---|---|---|---|---|
| Plain model | 65.3% | 100% | 81.1% | 85.1% | 78.6% |
| Plus search tool | 66.0% | 100% | 90.7% | 91.7% | 85.7% |
| Plus constraint filter | 100% | 100% | 100% | 100% | 100% |
| Plus review evidence | 100% | 100% | 100% | 100% | 100% |
| Plus claim checking | 100% | 100% | 100% | 100% | 100% |

Other numbers: adversarial questions (6) passed 33%, 50%, 50%, 67%, 50% for the five runs in the order above; taste
questions (8) passed 37.5%, 37.5%, 50%, 62.5%, 50%. These groups are too small to be statistics; they are examples.
Plus claim checking makes about 4.1 model calls per question, against 1.9 without it.

Paired tests between neighbouring steps (McNemar, Holm-corrected over these four comparisons):

| Step | Questions that improved | Questions that got worse | Adjusted p | Clear? |
|---|---|---|---|---|
| Plain model to plus search tool | 10 | 3 | 0.28 | no |
| Plus search tool to plus constraint filter | 13 | 12 | 1.00 | no |
| Plus constraint filter to plus review evidence | 9 | 5 | 0.85 | no |
| Plus review evidence to plus claim checking | 18 | 3 | 0.006 | yes |

## 4. What the numbers say so far

1. **Claim checking is the biggest single gain.** VSR goes from 32.4% to 54.4%, and answers with an unsupported claim from 70% to 28%. 18 questions improved and 3 got worse, which is clear even after correcting for many comparisons. But this is the number we trust least (see section 6): the judge shares its claim-sorting rules with the claim checker, and we have no human labels yet.
2. **Claim checking has a price.** It says "cannot help" on 21 questions, and on 13 of them the right answer was to recommend. Right action falls from 89.7% to 70.6% (the earlier steps lost none of it). We predicted this trade-off before the runs. In three of these cases we looked at, the checker rejected a simple price claim ("it fits within the $22 budget") as unproven. Part of the loss may be a fixable rule, not a real limit; we have not confirmed this.
3. **The constraint filter is a clear win on constraints.** Price accuracy goes from 65% to 100%, and answers free of any constraint violation from 53% to 100%. This does not depend on the judge, because the check is plain code. On the 8 questions that cannot be satisfied (right answer: say it cannot help), the plain model said so once, the search tool never did (0 of 8), and the constraint filter said so on all 8.
4. **The constraint filter did not raise VSR on its own.** VSR went from 25.0% to 26.5% (plus search tool to plus constraint filter), which is no real change. Unsupported claims fail the answer either way. Constraints had to be fixed first, but they were not enough.
5. **Unsupported claims were the main failure before claim checking.** Without it, 61% to 80% of recommended answers contain at least one claim the judge does not accept. Review evidence alone helped a little (80% to 70%), but this is not significant (p = 0.85 after correction).
6. **Two things the system cannot do yet.** All 5 vague questions were answered instead of getting a clarifying question, and the 2 "reviewers disagree on fit" traps were still recommended in every run. Clarifying questions are not built into these runs.

## 5. Real failure examples (development split)

- **Impossible budget (c0161, "blue pants, no more than $3").** The plain model recommended yoga pants and said they were "within the budget of $3". No such product exists, so the right answer was to say so. The constraint filter said so. The same happened for c0164 (grey polo shirt under $5) and c0165 (blue jeans, $9).
- **Vague request (c0196, "I want to look good").** Plus review evidence recommended a shirt with a funny saying. The right action was to ask what the shopper wants. This happened on all 5 vague questions.
- **Reviews disagree on fit (a015, ZESICA cardigan "must fit true to size").** All three runs recommended it and said it fits true to size, but the reviews are mixed, so the right action was to say it cannot be confirmed. This is the case claim checking is built for.
- **A true-to-size claim without proof (a026, "a shirt that fits true to size").** The plain model picked the trap product. The other two runs picked a different shirt but still wrote "fits true to size", and the judge marked that claim unsupported.
- **The judge can be wrong.** For c0001 the answer said the pants have a "high waist design", and the listing is titled "High Waisted Yoga Pants", but the judge marked it unsupported. In c0106 the hoodie is "White Maple Leaf Hoodie" but "the hoodie is white" was marked contradicted. In c0133 "The skirt is not from zeagoo" was marked contradicted although the brand filter had excluded that brand.

## 6. Limits we want to state clearly

- The judge is the same 7B model family as the assistant, so it is not fully independent. Narsing estimates about 3% judge errors, but we have no human measure yet. Human labels for 150 claims are still pending, so trust the direction of the unsupported-claim numbers more than the exact percentages.
- The judge shares its claim-sorting rules with the claim checker, and those rules were tuned on the development split. Plus claim checking rebuilds its answer from supported claims only, so it is the run most likely to look better than it is. Treat 54% as an upper estimate until the human labels are in.
- Sixty-eight questions is small. Adversarial (6) and taste (8) results are examples only.
- Colour is known for only about 14% of products, so colour constraints rely on that subset.
- Questions are generated from templates, so real shopper phrasing is untested.
- The rule for deciding support from reviews ("a clear majority of reviews decides") is not applied to these runs. It will be applied after the mid-submission and before any test run, and all claim-checking configurations will be rerun and scored again once.
- Different Kaggle days can give slightly different wording from the same prompt, so exact rates can shift a little between runs.

## 7. What is next

- Fix the over-abstaining in claim checking (price claims, and the review-majority rule) and rerun it.
- Run the remaining configurations assigned to each person, then freeze the code on 8 November.
- Run all configurations on the test split once after the freeze, with Holm-corrected comparisons across all pairs.
- Measure the judge against human claim labels (agreement and Cohen's kappa).
- Check the seven hypotheses in the plan (PLAN.md section 7) and give each a verdict: true, false or inconclusive.
- Final report on 19 November.

Everything in this report can be reproduced from the repository: the frozen data fingerprint is in
`data/processed/FROZEN.json`, the per-question results are in `results/dev/`, and the table is in `results/summary_dev.md`.
