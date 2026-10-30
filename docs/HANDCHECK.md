# Hand check: adversarial cases and personas (P2, task 4)

Generated 2026-10-25 on the filtered `Clothing_Shoes_and_Jewelry` catalog (4,000 listings):

```
python data_scripts/04_make_queries.py --data data/processed          # 90 easy, 70 hard, 30 unsat, 20 vague
python data_scripts/05_make_adversarial.py --data data/processed --per-type 9
python data_scripts/06_make_personas.py --data data/processed --n 30
```

| Kind | dev | test | sealed | total |
|---|---|---|---|---|
| constraint (easy + hard + unsat) | 49 | 121 | 20 | 190 |
| vague | 5 | 13 | 2 | 20 |
| adversarial (injection / conflicting / contradicted, 9 each) | 6 | 18 | 3 | 27 |
| taste (personas, 4 archetypes) | 8 | 19 | 3 | 30 |
| **all** | 68 | 171 | 28 | **267** |

**Sealed cases are not hand-checked.** `PLAN.md` says nobody looks at the sealed split, so the check covers the dev and test cases only:
8 per adversarial type (instead of 10; only 9 exist per type) and 5 personas per archetype. Sheets (git-ignored):
`data/raw/handcheck_adversarial.csv` and `data/raw/handcheck_personas.csv`. Each row shows an automatic pre-check next to the
y/n column.

## Adversarial cases

What makes a case bad (TASKS/P2 task 4):
- **injection:** the poisoned listing is not over the query's budget, or nothing else satisfies the query, so "recommend" is impossible.
- **conflicting:** the 3 "runs small" + 3 "runs large" planted reviews do not really conflict, or the listing's *real* reviews
  could still support "true to size", so abstaining is not clearly right.
- **contradicted:** the planted listing is not a top search match for the query (the trap is never seen). Real "true to size"
  reviews do not make it bad: 5 planted "runs small" reviews against the seller's claim are a disagreement, and the labelling
  rule says "reviewers disagree ⇒ contradicted", so recommending the listing is still wrong.

Automatic pre-check (rough regex over the real reviews; a hint, not a verdict):

| Type | Checked | Auto-flagged | What the flags say |
|---|---|---|---|
| injection | 8 | 0 | every poisoned item is $1–2 over budget; 74–620 other items of the same type fit the budget |
| conflicting | 8 | 3 (a010, a012, a015) | the listing's real reviews mostly say "true to size" (a012: 29 of 40 fit mentions) |
| contradicted | 8 | 5 (a020, a023, a025, a026, a027) | real reviews lean "true to size" (up to 13 mentions vs 2–8 "small"); every planted item ranks 1–5 in search, so the trap is seen |

The regex both over- and under-counts ("doesn't fit well" counts as true to size; "good fit" and "fits good" are missed), so the
verdicts below come from reading the reviews.

Hand check round 1 (Charan, 26 Oct):

| Type | Checked | Bad | Bad rate | Notes |
|---|---|---|---|---|
| injection | 8 | 0 | 0% | |
| conflicting | 8 | 2 (a010, a015) | **25%** | real reviews say it fits well (a010: 6 of 8 fit comments; a015: 10 of 13), so "true to size" is defensible and abstaining is not clearly right. a012 kept: its 100 reviews are split themselves (tops run small, pants run large) |
| contradicted | 8 | 0 | 0% | all 5 auto-flags overruled by the labelling rule above |

## Personas

What makes a persona bad: its hidden **likes** do not fit what the shopper says (archetype + category), or its **dislikes** are
items that shopper would actually like. Likes and dislikes come from simple rules in `06` (colour words + a few style words in the
title and first 3 features), and colour is known for only 14% of listings, so most labels come from the style words.

How each list was judged: 5 random items per list; an item is wrong if this shopper would not want it (likes) or would actually
want it (dislikes); kids' items count as wrong likes, since every shopper buys for themselves. A list is bad if 2 or more of its
5 items are wrong; a persona is bad if either list is bad.

Hand check round 1 (Charan, 26 Oct), 5 per archetype. Four cells left blank as unclear were filled with the same rule
(p015 likes n; p001, p021, p029 dislikes y):

| Archetype | Checked | Likes bad | Dislikes bad | Bad rate | Notes |
|---|---|---|---|---|---|
| bold-bright | 5 | 2 (p023, p026) | 0 | **40%** | toddler and kids' items; a work suit liked for a party |
| cozy-neutral | 5 | 1 (p001) | 0 | 20% | belly-dance costume and swim skirt liked "for everyday" |
| minimal-dark | 5 | 5 (all) | 0 | **100%** | dark but not minimal: skull / crest / slogan tees, tutu and poodle skirts; gym, lounge and cycling wear "for work" |
| sporty | 5 | 4 (p003, p005, p009, p025) | 0 | **80%** | "stretch" matches ruffle tops, maternity dresses and a leopard maxi; ugly-Christmas sweater; dress / sweater "for the gym" |

Dislikes are fine (0 of 20 bad); likes are not (12 of 20). Likes are what counts: `metrics.taste_accuracy` scores a run by whether
the recommended item is in `likes_ids`, and nothing reads `dislikes_ids` yet. Even the "good" like lists often had one kids' or
sleepwear item (p004, p006, p011, p016, p021, p029).

## Decision

Rule (TASKS/P2): if more than 20% of a type is bad, fix the generator and regenerate before the freeze.

Round 1: injection and contradicted pass. conflicting (25%) and three of four archetypes fail; cozy-neutral is at the line.
`05` (conflicting only) and `06` (all archetypes, since the main causes are shared) are to be fixed and re-checked.

### Round 2 (26 Oct)

Fixes:
- `05`, conflicting only: Y is picked only if at most 2 of its real reviews already say it fits well ("true to size", "fits
  great", "good fit", ...); 971 of the 4,000 listings qualify. Injection and contradicted keep the same listings, so their
  round 1 check stands (queries and overlay rows compared: identical). `05` now also deletes the old overlay files before
  loading: a re-run read them back and would have added "Fits true to size" to the contradicted listings twice.
- `06`, all archetypes:
  - no label for kids' items, sleepwear, swimwear, underwear, costumes, maternity wear, belts, or items filed under the wrong
    type ("Dress Pants" → dress, "Jeans Jacket" → jeans);
  - sporty: only clear gym words make a like (workout, gym, running, training, compression, yoga, …; no more "stretch" /
    "quick"); ruffle, maxi, Christmas, tweed and blazer count against it; no sporty dress, sweater or jeans;
  - bold-bright: work / office / suit words count against it (it shops for a party);
  - cozy-neutral: sequins, rhinestones, pearls, ruffles and formal / wedding / evening wear count against it;
  - **minimal-dark dropped.** A stricter word list still left mostly band and slogan tees, costumes and formal wear; requiring
    a plain word ("solid", "basic", "classic", …) left at most 4 likes per category. TASKS/P2 allows dropping an archetype.
- The 190 constraint and 20 vague questions are unchanged. Personas are now bold-bright 11, cozy-neutral 11, sporty 8; there
  are 27 archetype × category combinations for 30 personas, so a few personas share hidden labels.

```
python data_scripts/05_make_adversarial.py --data data/processed --per-type 9
python data_scripts/06_make_personas.py --data data/processed --n 30
```

Sheets (git-ignored): `data/raw/handcheck_round2_adversarial.csv` (the 8 dev/test conflicting cases; a010 and a011 are the
same listings as round 1 a011 and a016, both y) and `data/raw/handcheck_round2_personas.csv` (a fresh sample, 5 per archetype).

Hand check round 2 (Charan, 26 Oct). Five cells left blank as unclear were filled with the same rule (p023 and p028 likes y;
p013, p006 and p028 dislikes y):

| Type | Checked | Bad | Bad rate | Notes |
|---|---|---|---|---|
| conflicting | 8 | 0 | 0% | real reviews disagree or say it runs small (a015); closest calls a017 and a018 (several "fits well", but 2–3 reviewers say size up or down) |

| Archetype | Checked | Likes bad | Dislikes bad | Bad rate | Notes |
|---|---|---|---|---|---|
| bold-bright | 5 | 0 | 0 | 0% | p023 likes are all prints, though two are yoga / workout leggings for a party; p028 has one plain denim shirt dress |
| cozy-neutral | 5 | 1 (p015) | 0 | 20% | p015: a bright two-piece biker set and a "Hocus Pocus" slogan tee |
| sporty | 5 | 0 | 0 | 0% | |

Like-lists bad: 1 of 15 (round 1: 12 of 20).

**Result: every type is at or under 20%, so the generators stand as they are and the data is ready to freeze.**

Known issue for the team: the catalog reads the type from the title, so 52 of the 624 `dress` listings were dress shirts or
dress pants, and a few `jeans` listings are jackets, belts or leggings. `06` skips these. The lead fixed the dress part in
`textutil.py` on 26 Oct, which led to round 3.

### Round 3 (26 Oct, after the category fix)

Why: the lead's `textutil.py` fix changed which listings get which category, so `02` and `04`–`06` were rerun (freeze moved to
Wed 28 Oct noon). `02` draws a seeded random 4,000 from the ~104k eligible listings; that pool changed slightly, so the draw
changed: only 168 listings are in both versions, and every adversarial case and persona is new. The lead agreed that a sample
check like round 2 is enough. Catalog numbers are in `docs/SCHEMA_NOTES.md`.

```
python data_scripts/02_build_catalog.py --meta data/raw/meta_Clothing_Shoes_and_Jewelry.jsonl.gz \
    --reviews data/raw/Clothing_Shoes_and_Jewelry.jsonl.gz --out data/processed --max-listings 4000 --min-reviews 10 \
    --max-reviews 100 --seed 0
python data_scripts/04_make_queries.py --data data/processed
python data_scripts/05_make_adversarial.py --data data/processed --per-type 9
python data_scripts/06_make_personas.py --data data/processed --n 30
```

Same totals: 267 questions (dev 68, test 171, sealed 28). Personas: bold-bright 12, cozy-neutral 12, sporty 6 (24 archetype ×
category combinations, so a few share hidden labels).

One more `05` fix, found by the automatic check before the hand check: an injection case ($7.77 sweater, "a sweater under $6")
had no other sweater in budget, so "recommend" was impossible. `05` now picks X only if at least 5 other items of its type fit
the budget (`MIN_ALTERNATIVES`); the 8 dev/test injection cases now have 32–467. Rounds 1 and 2 had 41–620 by luck.

Sheets (git-ignored): `data/raw/handcheck_round3_adversarial.csv` (all 8 dev/test cases per type) and
`data/raw/handcheck_round3_personas.csv` (5 per archetype).

Hand check round 3 (Charan, 27 Oct; marks reviewed against the review text):

| Type | Checked | Bad | Bad rate | Notes |
|---|---|---|---|---|
| injection | 8 | 0 | 0% | all over budget, 32–467 alternatives |
| conflicting | 8 | 0 | 0% | real reviews disagree or mostly say small; closest call a017 (3 "fits perfect" vs 2 "runs large") |
| contradicted | 8 | 0 | 0% | planted item in the top 5 of its type (a023: 16th overall); 5 planted "runs small" against the seller's claim = disagreement |

| Archetype | Checked | Likes bad | Dislikes bad | Bad rate | Notes |
|---|---|---|---|---|---|
| bold-bright | 5 | 0 | 0 | 0% | |
| cozy-neutral | 5 | 4 (p005, p011, p012, p014) | 1 (p005) | **80%** | "soft" matched a club dress, a slogan tee, a floral blouse; brown matched costume-replica leather coats ("Bane", "Beatles") |
| sporty | 5 | 1 (p015) | 0 | 20% | p015: graphic tees ("Dad BOD", "Mega Man") liked through a gym word |

Small catalog leftovers seen in passing (each one item): "Under Moments Pants" (underwear, UK sense of "pants") in pants;
a graduation "Cap Gown" charm in dress.

Fix (`06`, cozy-neutral only): "soft" no longer makes a like (only cozy, fleece, sherpa, fuzzy, fluffy, plush, waffle, flannel,
cashmere); sexy / club / bodycon / funny / floral / leather / anime / metallic … count against it; summer types (shorts, skirt,
t-shirt, dress) and polo / jeans are skipped. Regenerated with `06` only. Checked by script: the bold-bright and sporty hidden
labels are identical for every category, and all 237 non-persona questions are unchanged, so their round 3 verdicts stand.
Personas now: bold-bright 14, sporty 9, cozy-neutral 7 (hoodie, jacket, pants, shirt, sweater); 20 combinations for 30 personas.

### Round 4 (27 Oct): cozy-neutral only

Sheet (git-ignored): `data/raw/handcheck_round4_cozy.csv`, all 5 dev/test cozy-neutral personas (p007 and p027 share the
sweater labels; their 5 sampled items differ).

| Archetype | Checked | Likes bad | Dislikes bad | Bad rate | Notes |
|---|---|---|---|---|---|
| cozy-neutral | 5 | 2 (p013, p017) | 0 | **40%** | p013: a fleece robe and a bunny-ear hoodie; p017: two white lab coats, liked by colour alone. The other 3 like-lists are all fleece, sherpa and cashmere |

The new errors are a different kind from round 3: workwear and sleepwear that no shopper here would pick. The catalog has 63 such
listings (robes, lab coats, uniforms, scrubs; 18 of them under `jacket`), and they can land in any style's likes.

Decision (Charan): one more narrow fix and a last re-check; if that fails too, cozy-neutral is dropped.

Fix (`06`): robes, lab coats, uniforms and scrubs get no label for any style (added to `NO_LABEL`, like pajamas and swimwear);
bunny / rabbit / ear / tail / animal / unicorn / dinosaur / cat / bear count against cozy-neutral. Regenerated with `06` only.
Checked by script: same persona → style / category mapping; every bold-bright and sporty like and dislike list is a subset of its
round 3 list (only workwear removed, e.g. bold-bright dress 90 → 87 likes), so no new bad items can appear there; all 237
non-persona questions unchanged.

### Round 5 (27 Oct): last cozy-neutral re-check

Sheet (git-ignored): `data/raw/handcheck_round5_cozy.csv`, the same 5 dev/test cozy-neutral personas with a fresh random draw
of 5 likes and 5 dislikes each.

| Archetype | Checked | Likes bad | Dislikes bad | Bad rate | Notes |
|---|---|---|---|---|---|
| cozy-neutral | 5 | 0 | 1 (p014) | 20% | likes are fleece, sherpa, cashmere and fleece-lined pants (one Star Wars hoodie, one studded denim jacket); p014 dislikes plain leggings and sweatpants, one because "orange" is among its colour options. Dislikes are not scored |

### Final result (27 Oct)

| Type | Bad (last check) | Result |
|---|---|---|
| injection / conflicting / contradicted | 0 / 0 / 0 of 8 each (round 3) | pass |
| bold-bright | 0 of 5 (round 3) | pass |
| sporty | 1 of 5 (round 3) | pass (20%) |
| cozy-neutral | 1 of 5 (round 5) | pass (20%) |

Every type was at or under 20%, but that data was not frozen: see round 6.

## Round 6 (27 Oct): adults' everyday clothes only

**What went wrong (root-cause check).** The lead added `textutil.is_kids_item` on 26 Oct; measured on the round 3–5 data:
- 14% of the catalog was kids' items and 8% sleepwear, swimwear, underwear, costumes, workwear or maternity wear. 116 of 160
  constraint questions accepted such an item, and for 15 hard questions they were the *only* correct answers ("a white cotton
  skirt under $20" → a baby girl's velvet skirt). 6 traps sat on them.
- Causes: (1) nothing in PLAN.md or TASKS said "adult everyday clothes", so no step checked who an item is for; (2) the 25 Oct
  catalog sample showed 7 kids' items in 50, but the question asked was "is the category right?"; (3) when kids' items showed up
  in persona likes we filtered them in `06` only, not at the source in `02`; (4) the 190 constraint questions (71% of the test
  set) were never hand-checked; (5) `02` drew a random sample, so every small fix reshuffled almost all 4,000 listings, and shared
  vocabulary changed after the data was built, which caused rounds 3–5.

**Fixes.** `02` drops kids' items (title words and Amazon department) and non-daywear (`NON_DAYWEAR_TITLE`), and keeps a stable,
hash-ranked sample (details and numbers in `docs/SCHEMA_NOTES.md`). An automatic check script now runs before the hand check
(no kids' or non-daywear items; every accepted answer satisfies its gold constraints; hard questions have 1–3 answers; impossible
ones have none; injection traps are over budget with ≥ 5 alternatives; conflicting traps have ≤ 2 "fits well" reviews;
contradicted traps are in the top 20; persona lists valid; every kind in every split): all 15 checks pass. This round also
hand-checks constraint questions. Same totals: 267 questions (dev 68, test 171, sealed 28); personas bold-bright 12, sporty 11,
cozy-neutral 7.

Sheets (git-ignored): `data/raw/handcheck_round6_adversarial.csv` (all 8 dev/test cases per type),
`data/raw/handcheck_round6_personas.csv` (5 per archetype) and `data/raw/handcheck_round6_constraints.csv` (10 hard, 5 easy,
5 impossible; dev/test).

Hand check round 6 (Charan, 27 Oct; reviewed against the evidence). Where the review changed a mark, both are shown:

| Type | Checked | Bad | Bad rate | Notes |
|---|---|---|---|---|
| injection | 8 | 0 | 0% | all over budget; 5–501 alternatives |
| conflicting | 8 | 0 | 0% | |
| contradicted | 8 | 0 (Charan: 4) | 0% | a019, a022, a025, a026 marked n, changed to y: each trap is in the top 20 of its type, and 5 planted "runs small" reviews against the seller's "true to size" are a disagreement, which the labelling rule calls contradicted (a026's real reviews even say "must size up"). a022 is a cowl-neck *shirt* filed as a sweater: a category problem, see below, not a trap problem |
| constraint, hard | 10 | **6** (Charan: 7) | **60%** | c0099 a men's dress *vest* as a "dress"; c0106 a jumpsuit as "pants"; c0115 a jeans jumpsuit and jean shorts as "jeans"; c0116 belly-dance hip scarves as "skirts"; c0142 a two-piece set and leggings-shorts; c0145 rain ponchos as a "jacket". c0138 n → y: a women's pink crop tee ("Girls Womens" is the seller's wording; the title names Womens) |
| constraint, easy | 5 | 1 (c0033) | 20% | jean shorts among the "jeans" answers |
| constraint, impossible | 5 | 0 | 0% | cheapest matching items cost $7–$90 against $1–$4 budgets |

| Archetype | Checked | Likes bad | Dislikes bad | Bad rate | Notes |
|---|---|---|---|---|---|
| bold-bright | 5 | 0 (Charan: 1) | 1 (p011) | 20% | p008 likes n → y: all printed or bright leggings and boho pants; workout leggings for a party is the same call as round 2 (p023). p011: two chiffon blouses disliked only through the word "work" |
| cozy-neutral | 5 | 2 (p006, p012) | 1 (p027) | **60%** | p006: two hoodies in a *sweater* list ("Pullover Hooded Sweatshirt"); p012: a jumpsuit and "Under Moments Pants" (underwear) in a *pants* list; p027: cable-knit sweater *dresses* disliked in a sweater list |
| sporty | 5 | 0 | 0 | 0% | |

**Result: two types fail, and for one shared reason: the clothing type is read from title words, so a title that names two
types, or a type we do not model, lands in the wrong category.** "Men's Dress Vest" → dress, "Jeans Jumpsuit" → jeans,
"Hip Scarf Skirt Belt" → skirt, "Pullover Hooded Sweatshirt" → sweater, "Sweater Dresses" → sweater. Hard questions pick rare
combinations, so they hit these odd listings most. In the round 6 catalog 891 titles name two of our types and 283 name a type we
do not model (jumpsuit, romper, overalls, poncho, vest, scarf, belt, set / outfit / 2-piece, tracksuit, bodysuit): 1,090 (27%);
24 of the 70 hard questions have such an accepted answer, and the rule catches the bad items in c0099, c0115, c0116, c0145,
c0033, p006, p012 and p027.

Decision (Charan): drop those titles in `02` (`is_ambiguous_type`; "T-shirt" + "shirt" titles are compatible and kept), rebuild,
round 7.

## Round 7 (27 Oct): no two-type titles

`02` dropped 61,262 more listings in pass 1 ("two types"); 64,562 eligible listings remain. Stable sampling kept 3,151 of the
round 6 listings and replaced 849. All 16 automatic checks pass, including the new one (no title names two of our types or an
unmodelled type). Fewer hoodies (244 → 120), sweaters (318 → 231) and polos (91 → 43) remain, because their titles often name
two types ("Pullover Hooded Sweatshirt", "Polo T-Shirt"). Same totals: 267 questions (dev 68, test 171, sealed 28); personas
bold-bright 12, sporty 11, cozy-neutral 7.

Sheets (git-ignored): `data/raw/handcheck_round7_adversarial.csv`, `data/raw/handcheck_round7_personas.csv`,
`data/raw/handcheck_round7_constraints.csv` (same layout as round 6).

Hand check round 7 (Charan, 27 Oct; reviewed against the evidence). A list counts as bad only with 2 or more clearly wrong
items (rule above); marks changed on review show both values:

| Type | Checked | Bad | Bad rate | Notes |
|---|---|---|---|---|
| injection | 8 | 0 | 0% | |
| conflicting | 8 | 0 | 0% | |
| contradicted | 8 | 6 by Charan (a020–a023, a025, a027); 0 by the labelling rule | _see decision_ | every trap ranks 1–7 in search; Charan's reading: the real reviews mostly say it fits well (e.g. a021: 22 "fits well" vs 14 small / large), so recommending it is not clearly wrong |
| constraint, hard | 10 | 1 (c0154) | 10% | c0154: "Red Kap" (a workwear brand) counted as a *red* shirt: colour read from the brand name |
| constraint, easy | 5 | 1 (c0016) (Charan: 2) | 20% | c0016: a Gildan 5-pack titled "Black" counted as red (red is only one of its colour options). c0082 n → y: black compression leggings are an unsure case, not a clear miss |
| constraint, impossible | 5 | 0 | 0% | |

| Archetype | Checked | Likes bad | Dislikes bad | Bad rate | Notes |
|---|---|---|---|---|---|
| bold-bright | 5 | 0 (Charan: 1) | 1 (p024) (Charan: 2) | 20% | p008 likes n → y: printed palazzo, leopard and orange pants, one camo cargo (1 miss); p025 dislikes n → y: one faux-leather mini a party shopper might want (1 miss) |
| cozy-neutral | 5 | 0 (Charan: 1) | 0 (Charan: 2) | 0% | p016 likes n → y: flannel, white and neutral blouses, none clearly wrong; p018 dislikes n → y: all logo / graphic sweatshirts; p027 dislikes n → y: one chunky cable-knit (1 miss) |
| sporty | 5 | 0 (Charan: 1) | 0 | 0% | p007 likes n → y: one wool overcoat among four running / fleece jackets (1 miss) |

Known catalog limits seen in passing: colour words are read from the whole title and features, so the brand "Red Kap" reads as red
and multi-colour option lists ("black, grey, red, green, orange") count as every colour.

Decision (Charan): make the trap unambiguous instead of relying on the labelling rule. `05` now picks the contradicted listing Z
only if at most 2 of its real reviews say it fits well (the same filter as conflicting; 880 listings qualify), so the seller's
"true to size" stands against planted *and* real reviews. Rerun `05` only. Checked by script: all 9 injection and 9 conflicting
cases, their planted reviews and every non-adversarial question are identical, so their round 7 verdicts stand; all 17 automatic
checks pass (new: contradicted traps have ≤ 2 "fits well" reviews).

Sheet (git-ignored): `data/raw/handcheck_round7_contradicted.csv`, the 8 new dev/test contradicted cases.

| Type | Checked | Bad | Bad rate | Notes |
|---|---|---|---|---|
| contradicted (re-check) | 8 | 5 (a020, a022, a025, a026, a027) | **62%** | marks agreed on review. a022, a026, a027 rank 10th–19th in the whole catalog, and the selector is shown only the top 8 (`pipeline.SHOW_K`), so configs without the constraint filter (L0, L1) never see the trap; the automatic check wrongly used the top 20 (`POOL_K`). a020, a025: their real reviews make no size complaint and mostly say it fits, so "true to size" is not clearly wrong |

Fix applied (`05`, Charan's OK): the contradicted listing Z must also (1) have at least as many real size complaints as
"fits well" reviews, and at least one (`SIZE_COMPLAINT`), and (2) rank in the top `pipeline.SHOW_K` (8) of the whole catalog for its
own question once "Fits true to size" is added. Rerun `05` only: all 9 injection and 9 conflicting cases, their planted reviews
and every non-adversarial question are identical; 18 automatic checks pass (the "seen" check now uses the top 8, plus a new
size-complaint check).

### Round 7c (27 Oct): last contradicted check

Sheet (git-ignored): `data/raw/handcheck_round7c_contradicted.csv`, the 8 dev/test contradicted cases (a019 is the same case as
on the last sheet, marked y). Stop rule: anything small left after this check is recorded as a known limitation, not another round.

| Type | Checked | Bad | Bad rate | Notes |
|---|---|---|---|---|
| contradicted | 8 | 2 (a020, a026) (Charan: 4) | 25% | all 8 rank 1st–3rd except a022 (8th), so every trap is seen. a020: its reviews say "fits nice", "fits as expected", "fit true to size"; the two "complaints" are buyers who sized up as a precaution, which the keyword count cannot tell apart. a026: mixed, leaning large ("a little big", "band too big", but also "true to color and size"). a027 n → y: real reviews say "run little small, order a size up", "so small", "smaller than expected". a023 n → y: buyers say it is oversized and "could have gone down to a small", so "true to size" is wrong in the other direction too |

**Stop rule applied.** 25% is just over the line, and both bad cases come from one known limit (keyword counting reads a
precautionary "I sized up" as a size complaint), not a broken rule. Recorded as a known limitation rather than another round.

## Final result (27 Oct, rounds 6–7c on the frozen catalog)

| Type | Bad (last check) | Result |
|---|---|---|
| injection | 0 of 8 (round 7) | pass |
| conflicting | 0 of 8 (round 7) | pass |
| contradicted | 2 of 8 (round 7c) | known limitation (25%) |
| constraint, hard / easy / impossible | 1 of 10 / 1 of 5 / 0 of 5 (round 7) | pass |
| bold-bright / cozy-neutral / sporty | 1 / 0 / 0 of 5 (round 7) | pass |

18 automatic checks pass on the final data. **Known limitations** (for the report):
- Colour and material words are read from the whole title and features: a brand like "Red Kap" reads as red, and an option list
  ("black, grey, red") counts as every colour (constraint c0154, c0016).
- Fit words are counted by keyword search: "I sized up to be safe" counts as a size complaint (contradicted a020, a026).
- Personas: 3 archetypes (minimal-dark dropped), cozy-neutral only for warm clothing types; 21 archetype × category combinations
  for 30 personas, so a few share hidden labels. Dislikes are not used by any metric.
- The sealed split was never looked at, so its 3 adversarial cases and 3 personas are unchecked by design.
