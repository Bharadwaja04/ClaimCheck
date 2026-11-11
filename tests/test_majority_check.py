import json
from types import SimpleNamespace

import pytest

from claimcheck.eval.majority_check import any_contradict_verdict, collect, majority_verdict, report, review_stances
from claimcheck.llm import LLMClient
from claimcheck.schemas import ReviewPassage

S, C, N = "support", "contradict", "none"


@pytest.mark.parametrize("stances, m, share, verdict", [
    ([S, S, C, N, N], 3, 2 / 3, "support"),             # 2 of 3: one odd review no longer decides
    ([S, C, C, N, N], 3, 2 / 3, "contradict"),
    ([S, S, C, C, N], 3, 2 / 3, "insufficient"),        # a real split
    ([S, S, N, N, N], 3, 2 / 3, "insufficient"),        # too few reviews talk about it
    ([S, S, N, N, N], 2, 2 / 3, "support"),
    ([N, N, N, N, N], 1, 0.6, "insufficient"),
    ([], 1, 0.6, "insufficient"),
])
def test_majority_verdict(stances, m, share, verdict):
    assert majority_verdict(stances, m, share) == verdict


def test_current_rule_on_the_same_answers():
    assert any_contradict_verdict([S, S, S, S, C]) == "contradict"
    assert any_contradict_verdict([S, N]) == "support"
    assert any_contradict_verdict([N]) == "insufficient"


class Replies(LLMClient):
    name = "fake"

    def __init__(self, reply):
        super().__init__()
        self.reply = reply

    def _generate(self, prompt, max_tokens, temperature):
        return json.dumps(self.reply)


def _review(i, listing="L1", text="soft cotton shirt fits great"):
    return ReviewPassage(review_id=f"{listing}-{i}", listing_id=listing, text=text)


def test_review_stances_reads_each_review():
    assert review_stances(Replies({"r1": S, "r2": C}), "claim", [_review(1), _review(2)]) == ([S, C], True)


@pytest.mark.parametrize("reply", [{"r1": S}, {"r1": S, "r2": "maybe"}, ["support", "none"]])
def test_review_stances_bad_reply_counts_as_none_and_is_reported(reply):
    st, ok = review_stances(Replies(reply), "claim", [_review(1), _review(2)])
    assert not ok and len(st) == 2 and C not in st


def test_collect_and_report(tmp_path, capsys):
    fit = [{"item_id": "F1", "claim": "fits great", "gold": "support",
            "reviews": [{"review_id": "F1-1", "text": "fits great"}, {"review_id": "F1-2", "text": "shirt fits great"}]}]
    runs = [{"query_id": "c1", "action": "abstain", "claims": [{"text": "fits great", "listing_id": "L1", "verdict": "insufficient",
                                                                "evidence_ids": ["L1-1", "L1-2", "gone"]}]},
            {"query_id": "c2", "action": "abstain", "claims": []}]
    queries = {"c1": {"query_id": "c1", "kind": "constraint", "expected_action": "recommend"},
               "c2": {"query_id": "c2", "kind": "constraint", "expected_action": "abstain"}}
    cat = SimpleNamespace(reviews={"L1": [_review(1), _review(2)]})
    rows = list(collect(Replies({"r1": S, "r2": S, "verdict": "support", "confidence": 0.9}), fit, runs, queries, cat))
    assert {r["source"] for r in rows} == {"fit", "run", "dev"}
    assert [r["missing_evidence"] for r in rows if r["source"] == "dev"] == [1, 1]
    path = tmp_path / "s.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    report(str(path))
    out = capsys.readouterr().out
    assert "current rule (any contradict)" in out and "min 3, share 0.67" in out
