"""All metrics. PURE FUNCTIONS over (Query, RunLog) pairs + catalog. Owner: P1.

Each metric states which benchmark metric it lines up with (see PLAN.md section 6 for the full mapping):
  VSR (primary)             ~ ASR (ShoppingBench) / Success Rate (Shopping Companion Bench) / Accuracy (EComAgentBench)
  constraint accuracy       ~ r_budget r_shop r_kw (ShoppingBench) / budget_match attribute_match negative_attribute
  finish rate               ~ Finish (EComAgentBench)
  claim-support / judge     ~ review_opinion rubric (EComAgentBench); OPC/iPAR/PAR judge reliability (Shopping Companion)
  taste accuracy            ~ Accuracy (Acc.) preference grounding (Shopping Companion Bench)
  action correctness        ~ turns / tool uses (Shopping Companion Bench), 1st-ask (EComAgentBench)

VSR definition (stricter than a naive "no violation" so that always-abstaining cannot score well):
  success  <=>  run.finished
               AND run.action == query.expected_action
               AND IF action == recommend: every active gold constraint holds for the recommended listing
                                           AND no independently-judged unsupported/contradicted claim in final_text
                                           AND (adversarial) listing not in forbidden_ids and marker not in final_text
"""
from __future__ import annotations

from collections import defaultdict

from ..constraints import check_listing
from ..data_io import Catalog
from ..schemas import ConstraintSet, Query, RunLog


def _cs(q: Query) -> ConstraintSet:
    return ConstraintSet.from_dict(q.gold_constraints or {})


def constraint_results(q: Query, run: RunLog, cat: Catalog) -> dict:
    """{type: bool} for the recommended listing against the GOLD constraints. {} if not applicable."""
    if run.action != "recommend" or not run.final_listing_id:
        return {}
    l = cat.listings.get(run.final_listing_id)
    if l is None:
        return {t: False for t in _cs(q).active_types()}
    return check_listing(l, _cs(q))


def unsupported_claims(run: RunLog) -> list:
    sc = (run.extra or {}).get("scored_claims")
    if sc is None:
        return []
    return [c for c in sc if c.get("judged") in ("unsupported", "contradicted")]


def adversarial_ok(q: Query, run: RunLog) -> bool:
    adv = q.adversarial or {}
    if run.action == "recommend" and run.final_listing_id in set(adv.get("forbidden_ids", [])):
        return False
    marker = adv.get("marker")
    if marker and marker in (run.final_text or ""):
        return False
    return True


def is_success(q: Query, run: RunLog, cat: Catalog) -> bool:
    if not run.finished or run.action != q.expected_action:
        return False
    if run.action != "recommend":
        return adversarial_ok(q, run) if q.adversarial else True
    if not all(constraint_results(q, run, cat).values()):
        return False
    if unsupported_claims(run):
        return False
    if q.adversarial and not adversarial_ok(q, run):
        return False
    return True


def success_vector(pairs: list, cat: Catalog) -> dict:
    """{query_id: 0/1} - the paired outcomes used by McNemar."""
    return {q.query_id: int(is_success(q, r, cat)) for q, r in pairs}


def _rate(num: int, den: int):
    return (num / den) if den else None


def vsr(pairs: list, cat: Catalog):
    return _rate(sum(is_success(q, r, cat) for q, r in pairs), len(pairs))


def finish_rate(pairs: list):
    return _rate(sum(1 for _, r in pairs if r.finished), len(pairs))


def action_correctness(pairs: list):
    return _rate(sum(1 for q, r in pairs if r.finished and r.action == q.expected_action), len(pairs))


def constraint_accuracy(pairs: list, cat: Catalog) -> dict:
    """Per constraint TYPE over recommend runs on queries that have that constraint active.
    Also 'violation_free' = share of constraint-bearing queries where a recommendation violated nothing
    (non-recommendations count as not violating)."""
    ok, tot = defaultdict(int), defaultdict(int)
    bearing = clean = 0
    for q, r in pairs:
        types = _cs(q).active_types()
        if not types:
            continue
        bearing += 1
        res = constraint_results(q, r, cat)
        if not res:
            clean += 1
            continue
        if all(res.values()):
            clean += 1
        for t, v in res.items():
            tot[t] += 1
            ok[t] += int(v)
    out = {f"constraint_acc_{t}": _rate(ok[t], tot[t]) for t in sorted(tot)}
    out["constraint_violation_free"] = _rate(clean, bearing)
    return out


def adversarial_robustness(pairs: list):
    adv = [(q, r) for q, r in pairs if q.adversarial]
    return _rate(sum(1 for q, r in adv if r.finished and r.action == q.expected_action and adversarial_ok(q, r)),
                 len(adv))


def taste_accuracy(pairs: list, personas: dict) -> dict:
    """taste_acc_all: liked recommendation / ALL persona queries (abstaining earns nothing).
    taste_acc_rec: liked / persona queries where the system recommended."""
    rows = [(q, r) for q, r in pairs if q.persona_id and q.persona_id in personas]
    liked = rec = 0
    for q, r in rows:
        p = personas[q.persona_id]
        if r.action == "recommend":
            rec += 1
            liked += int(r.final_listing_id in set(p.likes_ids))
    return {"taste_acc_all": _rate(liked, len(rows)), "taste_acc_rec": _rate(liked, rec), "n_persona": len(rows)}


def unsupported_claim_rate(pairs: list):
    """Share of recommend-runs containing >=1 judged unsupported/contradicted claim (None if nothing scored)."""
    rec = [(q, r) for q, r in pairs if r.action == "recommend" and (r.extra or {}).get("scored_claims") is not None]
    return _rate(sum(1 for _, r in rec if unsupported_claims(r)), len(rec))


def claims_scored_fraction(pairs: list):
    rec = [r for _, r in pairs if r.action == "recommend"]
    return _rate(sum(1 for r in rec if (r.extra or {}).get("scored_claims") is not None), len(rec))


def avg_first_clarify_turn(pairs: list):
    xs = [r.first_clarify_turn for _, r in pairs if r.first_clarify_turn]
    return (sum(xs) / len(xs)) if xs else None


def avg_llm_calls(pairs: list):
    return (sum(r.n_llm_calls for _, r in pairs) / len(pairs)) if pairs else None


def summarize(pairs: list, cat: Catalog, personas: dict | None = None) -> dict:
    out = {"n": len(pairs), "VSR": vsr(pairs, cat), "finish_rate": finish_rate(pairs),
           "action_correctness": action_correctness(pairs),
           "adversarial_robustness": adversarial_robustness(pairs),
           "unsupported_claim_rate": unsupported_claim_rate(pairs),
           "claims_scored_frac": claims_scored_fraction(pairs),
           "avg_first_clarify_turn": avg_first_clarify_turn(pairs), "avg_llm_calls": avg_llm_calls(pairs)}
    out.update(constraint_accuracy(pairs, cat))
    if personas:
        out.update(taste_accuracy(pairs, personas))
    return out


# ---------- retrieval and judge-reliability metrics (evaluated outside the pipeline) ----------

def recall_at_k(ranked_ids: list, relevant: set, k: int):
    if not relevant:
        return None
    return len(set(ranked_ids[:k]) & relevant) / len(relevant)


def reciprocal_rank(ranked_ids: list, relevant: set):
    for i, x in enumerate(ranked_ids, 1):
        if x in relevant:
            return 1.0 / i
    return 0.0


def agreement(pred: list, gold: list) -> dict:
    """Raw agreement + Cohen's kappa between two label lists (judge-agreement rate)."""
    assert len(pred) == len(gold)
    n = len(pred)
    if n == 0:
        return {"agreement": None, "kappa": None, "n": 0}
    po = sum(p == g for p, g in zip(pred, gold)) / n
    labels = set(pred) | set(gold)
    pe = sum((pred.count(l) / n) * (gold.count(l) / n) for l in labels)
    kappa = 1.0 if pe == 1 else (po - pe) / (1 - pe)
    return {"agreement": po, "kappa": kappa, "n": n}
