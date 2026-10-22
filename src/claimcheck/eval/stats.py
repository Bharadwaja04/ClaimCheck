"""Paired significance tests. No scipy needed. Owner: P1.

Every configuration is run on the SAME queries, so outcomes are paired.
  mcnemar_exact(b, c)      binary outcomes (VSR success/fail): b = A ok & B fail, c = A fail & B ok. Exact two-sided.
  paired_bootstrap(a, b)   continuous per-query scores: mean difference + 95% CI + two-sided p
  holm(pvals)              Holm-Bonferroni step-down. REQUIRED here: the ablation grid runs ~30 comparisons, so
                           uncorrected p<0.05 would give false "improvements" by chance.
"""
from __future__ import annotations

import random
from math import comb


def mcnemar_exact(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = 2 * sum(comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    return min(1.0, p)


def paired_counts(a: dict, b: dict) -> tuple:
    """a, b: {query_id: 0/1}. Returns (both_ok, only_a, only_b, both_fail) over shared query ids."""
    ids = sorted(set(a) & set(b))
    both = sum(1 for i in ids if a[i] and b[i])
    only_a = sum(1 for i in ids if a[i] and not b[i])
    only_b = sum(1 for i in ids if b[i] and not a[i])
    neither = sum(1 for i in ids if not a[i] and not b[i])
    return both, only_a, only_b, neither


def compare_binary(a: dict, b: dict) -> dict:
    both, only_a, only_b, neither = paired_counts(a, b)
    n = both + only_a + only_b + neither
    return {"n": n, "a_rate": (both + only_a) / n if n else None, "b_rate": (both + only_b) / n if n else None,
            "only_a": only_a, "only_b": only_b, "p": mcnemar_exact(only_a, only_b)}


def paired_bootstrap(a: dict, b: dict, n_boot: int = 2000, seed: int = 0) -> dict:
    ids = sorted(set(a) & set(b))
    diffs = [a[i] - b[i] for i in ids]
    n = len(diffs)
    if n == 0:
        return {"n": 0, "mean_diff": None, "ci_lo": None, "ci_hi": None, "p": None}
    rng = random.Random(seed)
    means = []
    for _ in range(n_boot):
        s = [diffs[rng.randrange(n)] for _ in range(n)]
        means.append(sum(s) / n)
    means.sort()
    obs = sum(diffs) / n
    centred = [m - obs for m in means]
    p = sum(1 for m in centred if abs(m) >= abs(obs)) / n_boot
    return {"n": n, "mean_diff": obs, "ci_lo": means[int(0.025 * n_boot)], "ci_hi": means[int(0.975 * n_boot) - 1],
            "p": max(p, 1.0 / n_boot)}


def holm(pvals: dict) -> dict:
    """{name: p} -> {name: adjusted p}. Monotone step-down Holm-Bonferroni."""
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m = len(items)
    adj, running = {}, 0.0
    for i, (k, p) in enumerate(items):
        running = max(running, min(1.0, (m - i) * p))
        adj[k] = running
    return adj
