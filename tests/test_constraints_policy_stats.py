import pytest

from claimcheck.constraints import build_brand_vocab, check_listing, filter_listings, parse_constraints, satisfies
from claimcheck.eval.metrics import agreement, recall_at_k, reciprocal_rank
from claimcheck.eval.stats import compare_binary, holm, mcnemar_exact, paired_bootstrap
from claimcheck.policy import decide_action
from claimcheck.schemas import ConstraintSet, Listing
from claimcheck.textutil import parse_price


def test_parse_price_forms():
    assert parse_price("$12.99") == 12.99
    assert parse_price(15) == 15.0
    assert parse_price("from $5.00 to $9") == 5.0
    assert parse_price(None) is None and parse_price("n/a") is None and parse_price(0) is None


def test_parse_constraints_basic(catalog):
    vocab = build_brand_vocab(catalog.all_listings())
    cs = parse_constraints("I want a black cotton t-shirt under $25 and not from nike", vocab)
    assert cs.max_price == 25 and cs.colors_include == ["black"] and cs.materials_include == ["cotton"]
    assert cs.brands_exclude == ["nike"] and cs.brands_include == []


def test_parse_constraints_range_and_negation():
    cs = parse_constraints("between $20 and $40, no polyester, avoid white", frozenset())
    assert (cs.min_price, cs.max_price) == (20, 40)
    assert cs.materials_exclude == ["polyester"] and cs.colors_exclude == ["white"]
    assert parse_constraints("something nice", frozenset()).is_empty()


def test_check_listing_and_missing_price():
    l = Listing(listing_id="x", title="t", brand="gap", price=None, colors=["black"], materials=["cotton"])
    assert check_listing(l, ConstraintSet(max_price=30)) == {"price": False}      # unknown price never "passes"
    l.price = 20
    cs = ConstraintSet(max_price=30, colors_include=["black"], brands_exclude=["nike"])
    assert check_listing(l, cs) == {"price": True, "brand": True, "colour": True}
    assert satisfies(l, cs) and not satisfies(l, ConstraintSet(colors_exclude=["black"]))


def test_filter_fixture(catalog):
    vocab = build_brand_vocab(catalog.all_listings())
    cs = parse_constraints("black cotton t-shirt under $20 not uniqlo", vocab)
    ids = {l.listing_id for l in filter_listings(catalog.all_listings(), cs)}
    assert ids == {"B002", "B011"}


def test_policy_order():
    d = decide_action
    assert d(vague_unresolved=True, n_candidates=5, has_selection=True, verification_on=True, claim_verdicts=["support"]) == "clarify"
    assert d(vague_unresolved=False, n_candidates=0, has_selection=False, verification_on=False, claim_verdicts=[]) == "abstain"
    assert d(vague_unresolved=False, n_candidates=3, has_selection=False, verification_on=False, claim_verdicts=[]) == "abstain"
    assert d(vague_unresolved=False, n_candidates=3, has_selection=True, verification_on=True, claim_verdicts=["insufficient", "contradict"]) == "abstain"
    assert d(vague_unresolved=False, n_candidates=3, has_selection=True, verification_on=True, claim_verdicts=["insufficient", "support"]) == "recommend"
    assert d(vague_unresolved=False, n_candidates=3, has_selection=True, verification_on=True, claim_verdicts=[]) == "recommend"
    assert d(vague_unresolved=False, n_candidates=3, has_selection=True, verification_on=False, claim_verdicts=[]) == "recommend"


def test_mcnemar_known_values():
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(5, 5) == 1.0
    assert mcnemar_exact(0, 10) == pytest.approx(2 / 1024)
    assert mcnemar_exact(2, 8) == pytest.approx(0.109375)


def test_compare_binary():
    a = {f"q{i}": 1 for i in range(10)}
    b = {f"q{i}": 0 for i in range(10)}
    r = compare_binary(a, b)
    assert r["only_a"] == 10 and r["only_b"] == 0 and r["p"] == pytest.approx(2 / 1024)


def test_holm_monotone_and_known():
    adj = holm({"a": 0.01, "b": 0.04, "c": 0.03})
    assert adj["a"] == pytest.approx(0.03) and adj["c"] == pytest.approx(0.06) and adj["b"] == pytest.approx(0.06)


def test_bootstrap_zero_diff():
    a = {f"q{i}": float(i % 2) for i in range(20)}
    r = paired_bootstrap(a, dict(a))
    assert r["mean_diff"] == 0 and r["ci_lo"] == 0 and r["ci_hi"] == 0


def test_agreement_kappa():
    r = agreement(["a", "a", "b", "b"], ["a", "a", "b", "b"])
    assert r["agreement"] == 1 and r["kappa"] == 1
    r = agreement(["a", "b", "a", "b"], ["b", "a", "b", "a"])
    assert r["agreement"] == 0 and r["kappa"] == pytest.approx(-1)


def test_retrieval_metrics():
    assert recall_at_k(["a", "b", "c"], {"b", "z"}, 2) == 0.5
    assert reciprocal_rank(["a", "b", "c"], {"c"}) == pytest.approx(1 / 3)
    assert recall_at_k(["a"], set(), 3) is None


def test_no_more_than_is_a_max_not_also_a_min():
    from claimcheck.constraints import parse_constraints
    cs = parse_constraints("Can you suggest a blue dress, no more than $35?")
    assert (cs.max_price, cs.min_price) == (35.0, None)
    cs = parse_constraints("a red top, more than $20 but under $50")
    assert (cs.max_price, cs.min_price) == (50.0, 20.0)
    cs = parse_constraints("recover from a cold, cover up")      # 'over' inside another word is not a price word
    assert (cs.max_price, cs.min_price) == (None, None)
