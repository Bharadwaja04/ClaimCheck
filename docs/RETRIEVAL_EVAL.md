# Review retrieval: BM25 against dense (P3, brief task 7)

**Run 11 Nov 2026 on Kaggle**, `python -m claimcheck.eval.retrieval_eval --data-dir data/processed --k 5` (and `--k 10`),
code from branch `p2/retrieval-labels` (`2cfc62b`), catalog from the frozen Kaggle dataset `claimcheck-data`.

**Labels:** Charan's `data/processed/retrieval_labels.jsonl`: 114 (listing, claim) groups on 40 listings, every group with at
least one relevant review (2 to 15 per group). The candidates shown to the labeller were pooled from BM25 and dense, so
neither retriever chose the reviews on its own (`labels/retrieval_sheet.csv`).

## Result

| Retriever | Recall@5 | Recall@10 | MRR |
|---|---|---|---|
| BM25 | 0.378 | 0.478 | 0.819 |
| **dense** | **0.531** | **0.841** | **0.901** (0.903 at k = 10) |
| best possible | 0.685 | 0.920 | 1.0 |

"Best possible" is the recall a perfect retriever would get: 74 of the 114 groups have more than 5 relevant reviews, and 35
have more than 10, so recall cannot reach 1.0 at that k. As a share of the best possible, dense finds 78% (k = 5) and 91%
(k = 10) of what it could; BM25 finds 55% and 52%.

## Reading

- **Dense is better on every number**, and the gap grows with k: BM25 hardly improves from 5 to 10 reviews, dense goes from
  0.53 to 0.84.
- MRR is high for both (0.82 and 0.90): both usually put a relevant review near the top, so the first excerpt is often
  right either way. The difference is in finding the rest.
- **Proposal: keep dense as the default retriever** (it already is in `config.py`). `F-BM25` then measures what this choice
  is worth end to end.

## Limits

- 114 groups on 40 listings; no significance test (per-group scores were not saved).
- Reviews outside the pooled candidates were never labelled, so a relevant review that neither retriever found counts as
  not relevant for both.
- The pipeline uses 5 reviews per claim, so Recall@5 is the number that matters for the runs.
