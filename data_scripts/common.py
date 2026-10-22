"""Shared helpers for the data scripts. Standalone: only needs the repo's src/ on the path."""
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


def open_text(path):
    p = str(path)
    return gzip.open(p, "rt", encoding="utf-8") if p.endswith(".gz") else open(p, "r", encoding="utf-8")


def iter_records(path, limit=None):
    """Yield dicts from .jsonl / .jsonl.gz / .json (either a JSON array or JSON-lines, as the Kaggle fit files are)."""
    with open_text(path) as f:
        first = f.read(1)
    with open_text(path) as f:
        if first == "[":
            for i, r in enumerate(json.load(f)):
                if limit and i >= limit:
                    return
                yield r
            return
        for i, line in enumerate(f):
            if limit and i >= limit:
                return
            line = line.strip()
            if line:
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


def first_present(d: dict, names, default=None):
    """Schema-tolerant getter: first key in `names` that exists and is not None/''. Column names in the fit files
    were taken from secondary sources - run 01_inspect_schema.py and fix FIELD_ALIASES if reality differs."""
    for n in names:
        if n in d and d[n] not in (None, ""):
            return d[n]
    return default
