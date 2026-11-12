import importlib.util
from pathlib import Path

import pytest

from claimcheck.data_io import load_queries
from claimcheck.schemas import RunLog

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "companion_metrics.py"
spec = importlib.util.spec_from_file_location("companion_metrics", SCRIPT)
CM = importlib.util.module_from_spec(spec)
spec.loader.exec_module(CM)


def _run(qid, action="recommend", listing="B001", claims=None):
    extra = {} if claims is None else {"scored_claims": claims}
    return RunLog(run_id="x", config="T", query_id=qid, action=action, finished=True,
                  final_listing_id=listing if action == "recommend" else None, final_text="I recommend x", extra=extra)


@pytest.fixture()
def q01(fixdir):
    return next(q for q in load_queries(fixdir) if q.query_id == "q01")


def test_answer_with_no_checked_claim_is_a_vsr_success_but_not_a_strict_one(q01, catalog):
    r = _run("q01", claims=[])
    assert CM.is_strict_success(q01, r, catalog) is False
    from claimcheck.eval import metrics as M
    assert M.is_success(q01, r, catalog) is True


def test_supported_claim_counts_in_both(q01, catalog):
    r = _run("q01", claims=[{"text": "It is soft.", "judged": "supported"}])
    assert CM.is_strict_success(q01, r, catalog) is True


def test_unsupported_claim_fails_both(q01, catalog):
    r = _run("q01", claims=[{"text": "It is soft.", "judged": "unsupported"}])
    assert CM.is_strict_success(q01, r, catalog) is False


def test_companion_shares(q01, catalog):
    pairs = [(q01, _run("q01", claims=[])), (q01, _run("q01", claims=[{"text": "a", "judged": "supported"}]))]
    out = CM.companion(pairs, catalog)
    assert out["VSR"] == 1.0 and out["vsr_strict"] == 0.5 and out["rec_no_checked_claim"] == 0.5


def test_missing_judge_scores_are_reported(q01, catalog):
    out = CM.companion([(q01, _run("q01", claims=None))], catalog)
    assert out["scored_files_missing"] == 1
