# Decision log (one line per change to the plan; newest at the bottom)

Format: date · what changed · why · who decided · what must be rerun (PLAN.md section 15.4)

| Date | Change | Why | Decided by | Rerun |
|---|---|---|---|---|
| 2026-10-22 | Plan fixed: 21 configs, 3 tracks, deadlines Fri 30 Oct (mid) and Thu 19 Nov (final) | team kickoff | Bharadwaj | – |
| 2026-10-22 | Bharadwaj = P1 (lead, integrator). P2 and P3 = Charan and Narsing, assignment pending | – | Bharadwaj | – |
| 2026-10-22 | ASSUMPTION: mid-submission = working end-to-end system + first dev numbers (L0–L4) | not yet confirmed with the course | Bharadwaj | confirm by 24 Oct |
| 2026-10-22 | Provisional tracks: Charan = P2 (data and labels), Narsing = P3 (AI parts). Swap with `scripts/set_team.py` before launch | handles collected; no preference stated yet | Bharadwaj | – |
| 2026-10-24 | Catalog source: `Amazon_Fashion` → `Clothing_Shoes_and_Jewelry` (PLAN.md §15.2) | `Amazon_Fashion` has 8.2% priced rows and gives only 920 listings with ≥10 reviews (target 3,000–5,000); details in `docs/SCHEMA_NOTES.md` | Bharadwaj + Charan | 02–06 (before freeze; nothing run yet) |
| 2026-10-25 | `02` drops non-garments that carry a clothing word (Amazon category path Shoes/Watches/Jewelry/Accessories/…, plus a short title word list) | hand check: 4 of 20 listings wrong (dress shoes, belts, costume wings); ~9% of the catalog affected, mostly `dress` | Bharadwaj + Charan | 02–06 (before freeze) |
| 2026-10-26 | Personas: `minimal-dark` dropped, so 3 archetypes instead of the 4 in PLAN.md (§ risks, § limitations); `05` conflicting cases and `06` like rules tightened | hand check round 1: conflicting 2/8 bad, persona like-lists 12/20 bad, minimal-dark 5/5 bad; details in `docs/HANDCHECK.md` | Charan (Bharadwaj to confirm) | 05–06 (done, before freeze) |
