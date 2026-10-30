# Brief — P2: Data & labels owner

**Your job decides whether the whole study is credible: the frozen dataset and the human labels.** Read `PLAN.md` §4, §6
first. Nothing here needs a GPU except you may use Kaggle notebooks for the big files.

## How your work is checked (so nobody has to ask "is it done?")
Your work counts **only when it is committed and pushed to GitHub by you, from your own account**. The lead runs
`make progress REMOTE=1`, which reads the repository against `milestones.json` (your rows are the `p2` ones) and lists who committed what.
- Push at least once a day, small commits, through a pull request (see `CONTRIBUTING.md`). Unpushed files on your laptop or in a Kaggle session do not exist for the team.
- Set your identity once: `git config user.name "Your Name"` and `git config user.email <the email on your GitHub account>`. The tool matches commits to you by that name or email (`team.json`).
- Your assistant may draft code, but **you** read the diff, run `make test`, commit and push. Do not let an agent commit or push for you.
- Append 3 lines to `STATUS.md` every evening.

## You own
`data_scripts/01–07` · `data/processed/` · `labels/` · the Kaggle Dataset with `listings.jsonl` + `reviews.jsonl` ·
**all human labelling**. You also run (Kaggle): `L1 L4 L7 F-R F-O S-R F-BM25` once data is frozen (`python -m claimcheck.assign p2`). **L1 (base + search tool) and L4 on `dev` are 30 Oct deliverables.**

## Tasks in order (each command has a "sanity check" — if it fails, stop and tell the lead)

1. **Thu 22 / Fri 23 — look at the REAL files before anything else.**
   Download (verify these URLs/names in a browser — they could not be checked when the plan was written):
   - Amazon Reviews 2023 `Amazon_Fashion`: https://amazon-reviews-2023.github.io/ → files `meta_Amazon_Fashion.jsonl.gz`, `Amazon_Fashion.jsonl.gz`
     (UCSD: `https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw/{meta_categories,review_categories}/…`;
     or Hugging Face `McAuley-Lab/Amazon-Reviews-2023`, configs `raw_meta_Amazon_Fashion` / `raw_review_Amazon_Fashion`)
   - ModCloth + RentTheRunway: https://www.kaggle.com/datasets/rmisra/clothing-fit-dataset-for-size-recommendation (`modcloth_final_data.json`, `renttherunway_final_data.json`)

   ```bash
   python data_scripts/01_inspect_schema.py data/raw/meta_Amazon_Fashion.jsonl.gz
   python data_scripts/01_inspect_schema.py data/raw/Amazon_Fashion.jsonl.gz
   python data_scripts/01_inspect_schema.py data/raw/modcloth_final_data.json
   python data_scripts/01_inspect_schema.py data/raw/renttherunway_final_data.json
   ```
   Save the output in `docs/SCHEMA_NOTES.md` and **push it the same day** (checked by `make progress`). **Sanity checks:** meta has `parent_asin, title, price, store, features`; reviews have
   `parent_asin, text, helpful_vote`; the fit files have a `fit` column with values small/fit/large. Note the **parseable price %** —
   if it is below ~15% of rows, tell the lead (we may switch to `Clothing_Shoes_and_Jewelry`). If any name differs, fix
   `build_listing()` in `02` / `FIELD_ALIASES` in `03` and note it.

2. **Fri–Sat — build the catalog.**
   `python data_scripts/02_build_catalog.py --meta … --reviews … --out data/processed --limit 200000` first (fast), then without `--limit`.
   **Sanity checks:** printed category mix has ≥ 5 categories with ≥ 100 listings each; 3,000–5,000 listings; median ~15+ reviews.
   Open 20 random listings by eye: does the parsed colour/category match the title? Send the lead 50 titles with their parsed fields
   (lead may tweak vocabularies — **before** the freeze only).

3. **Sat–Sun — fit labels and queries.**
   `python data_scripts/03_build_fit_labels.py --modcloth … --rtr … --out data/processed`
   `python data_scripts/04_make_queries.py --data data/processed`
   **Sanity checks:** `fit_claim_eval.jsonl` has ≥ 200 rows; query counts match the table in `PLAN.md` §4.5 (the script warns if short);
   each kind appears in dev, test and sealed.

4. **Sun–Mon — adversarial + personas, and HAND-CHECK before scaling.**
   `python data_scripts/05_make_adversarial.py --data data/processed --per-type 9` · `python data_scripts/06_make_personas.py --data data/processed --n 30`
   Hand-check **10 random cases per adversarial type** and **5 personas per archetype**:
   - injection: is the poisoned listing really *over budget* for its query (so recommending it is wrong)?
   - conflicting: do the 3+3 planted reviews really conflict, and is there no way the claim could be supported?
   - contradicted: is the planted listing the top BM25 match for the query?
   - personas: do the likes/dislikes make sense for the archetype? If an archetype is nonsense, tighten its rule in `06` or drop it.
   Record what you checked and the failure rate in `docs/HANDCHECK.md`. If > 20% of a type is bad, fix the generator, regenerate.

5. **Tue 27 — freeze.** After the lead says go: `python data_scripts/07_freeze.py --data data/processed`; commit `FROZEN.json`,
   `queries.jsonl`, `personas.jsonl`, `overlay_*.jsonl`; upload `listings.jsonl` + `reviews.jsonl` as a Kaggle Dataset, share with the team,
   put the slug in `README.md`. **From now on `data/processed/` is read-only.**

6. **Wed 28 → — labelling (the bit that takes real human time).**
   - *Claims:* after the first scored runs exist: `python -m claimcheck.eval.make_label_sheet --results results --split dev --n 150`
     → `labels/claim_labels.csv`. Label `human_label` ∈ {supported, unsupported, contradicted}. **Rule:** FACT claims (price, brand,
     colour, material) are judged against the LISTING line; EXPERIENCE claims (fit, softness, durability, quality, value) **only against the
     review excerpts** — listing marketing text does not count. A clear majority of the reviews that mention the claim decides (support or contradict; the exact numbers are in docs/DECISIONS.md, 2026-10-30); a real split ⇒ insufficient. Not mentioned ⇒ unsupported.
     **Two people label the same 30 rows**; report their agreement (it caps how good any judge can look).
   - *Retrieval:* `python -m claimcheck.eval.retrieval_sheet make --n-listings 40` → label `relevant` (1 if the passage speaks to the claim, either
     way) → `python -m claimcheck.eval.retrieval_sheet collect`. Target ≥ 100 (listing, claim) rows with at least one relevant passage.
   - Targets: 60/150 claim labels by Thu 29; all 150 (+30 doubled) by 5 Nov; retrieval labels by 5 Nov.

7. **After the freeze.** Run your configs (`make run OWNER=p2 SPLIT=dev TIER=1`, later `SPLIT=test TIER=3`), then
   `python -m claimcheck.eval.judge_agreement --labels labels/claim_labels.csv --llm vllm` and report agreement + κ: paste the output into `docs/JUDGE_AGREEMENT.md` and commit (checked by `make progress`).

## Done criteria
`FROZEN.json` committed · `docs/SCHEMA_NOTES.md` and `docs/HANDCHECK.md` written · Kaggle Dataset shared ·
claim labels (150, 30 doubled) and retrieval labels committed · judge-agreement number reported.

## Do not
Edit `data/processed/*` after the freeze · look at or run the `sealed` split · "improve" gold labels after seeing model outputs (that is label leakage).

## Starter prompt for your agent
> You are helping the data owner of the ClaimCheck project. Read `PLAN.md` and `TASKS/P2_data_labels.md`. You may edit only
> `data_scripts/`, `labels/`, `docs/` and (before the freeze) `data/processed/`. The real Amazon/ModCloth column names and file URLs
> are UNVERIFIED — inspect the real files with `01_inspect_schema.py` before changing any script, and never invent a column name.
> Never edit data after `FROZEN.json` exists. Do task 1, report the schema output to me, then continue.
