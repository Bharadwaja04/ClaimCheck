import gzip
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "title_check.py"), *args],
                          capture_output=True, text=True, check=True, cwd=ROOT).stdout


def test_sample_mode_shows_parsed_fields():
    out = run("--listings", "tests/fixtures/listings.jsonl", "-n", "3")
    assert "parsed: cat=" in out and "category mix" in out


def test_raw_meta_mode_reports_dropped_titles(tmp_path):
    p = tmp_path / "meta.jsonl.gz"
    rows = [{"title": "Fuzzy Slippers", "price": "$7"}, {"title": "Cotton Polo Shirt", "price": 20},
            {"title": "Polo no price", "price": None}]
    with gzip.open(p, "wt") as f:
        f.write("\n".join(json.dumps(r) for r in rows))
    out = run("--listings", str(tmp_path / "none.jsonl"), "--meta", str(p))
    assert "kept (category found): 1" in out and "dropped (no category): 1" in out
    assert "no parseable price: 1" in out and "slippers" in out
