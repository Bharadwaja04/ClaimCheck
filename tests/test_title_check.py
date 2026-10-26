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


def test_compound_clothing_phrases():
    from claimcheck.textutil import detect_categories as d
    assert d("Men's Dress Shirt Slim Fit") == ["shirt"]
    assert d("Women Dress Pants Stretch") == ["pants"]
    assert d("Floral Shirt Dress") == ["dress"] and d("T-Shirt Dress Casual") == ["dress"]
    assert d("Mens Dress Shoes") == []                      # not a modelled type: swallowed, not read as 'dress'
    assert d("red summer dress") == ["dress"] and d("polo shirt") == ["polo"]


def test_recheck_reports_changed_categories(tmp_path):
    p = tmp_path / "l.jsonl"
    rows = [{"listing_id": "a", "title": "Mens Dress Shirt", "category": "dress", "price": 20},
            {"listing_id": "b", "title": "Mens Dress Shoes", "category": "dress", "price": 20},
            {"listing_id": "c", "title": "Red Dress", "category": "dress", "price": 20}]
    p.write_text("\n".join(json.dumps(r) for r in rows))
    out = run("--listings", str(p), "-n", "1")
    assert "1 listings change category, 1 would be dropped" in out and "dress -> shirt" in out


def test_is_kids_item():
    from claimcheck.textutil import is_kids_item as k
    for t in ("Nautica Girls Short Sleeve Fashion Dress", "Baby Girls Romper Dress Set", "Paw Patrol Unisex-Baby Potty Training Pants",
              "Alpha Industries Big Boys' Nasa MA-1 Bomber Jacket", "Toddler Kids Ugly Christmas Sweaters",
              "Shock Doctor Compression Shorts Youth"):
        assert k(t), t
    for t in ("Women's Oversized Boyfriend Denim Jacket", "Boy Shorts Panty Shapewear", "Baby Blue Cotton Dress for Women",
              "Dickies Juniors' Solid V-Neck T-Shirt", "Crazy Girls Womens Plain Bodycon Midi Dress",
              "OCHENTA Men & Boys Lightweight Button Down Hawaiian Shirt", "Red cotton t-shirt"):
        assert not k(t), t
    assert k("Plain Tee", department="Girls") and not k("Plain Tee", department="Women")
