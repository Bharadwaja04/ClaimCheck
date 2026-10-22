import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
FIX = ROOT / "tests" / "fixtures"


@pytest.fixture(scope="session")
def fixdir():
    return FIX


@pytest.fixture()
def catalog(fixdir):
    from claimcheck.data_io import load_catalog
    return load_catalog(fixdir)


@pytest.fixture()
def deps(catalog):
    from claimcheck.llm import MockLLM
    from claimcheck.pipeline import build_deps
    from claimcheck.review_retrieval import make_retriever

    # dense needs sentence-transformers; tests use BM25 for both so they run anywhere
    return build_deps(MockLLM(), catalog, retriever_factory=lambda kind, cat: make_retriever("bm25", cat))
