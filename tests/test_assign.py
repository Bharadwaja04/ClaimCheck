from pathlib import Path

from claimcheck import config as cfg
from claimcheck.assign import configs_for, load

ROOT = Path(__file__).resolve().parent.parent


def test_every_config_assigned_exactly_once():
    a = load(ROOT / "assignments.json")
    flat = [c for v in a.values() for c in v]
    assert sorted(flat) == sorted(cfg.names()), (set(cfg.names()) ^ set(flat), "duplicates" if len(flat) != len(set(flat)) else "")


def test_tier1_covered_and_mid_submission_owners():
    t1 = [c for o in load(ROOT / "assignments.json") for c in configs_for(o, 1, ROOT / "assignments.json")]
    assert sorted(t1) == ["L0", "L1", "L2", "L3", "L4"]


def test_move_and_drop_keep_every_config_exactly_once(tmp_path):
    from claimcheck.assign import drop, move, save
    a = load(ROOT / "assignments.json")
    m = move(a, "F-V", "p3")
    assert "F-V" in m["p3"] and "F-V" not in m["p2"]
    assert sorted(c for v in m.values() for c in v) == sorted(cfg.names())
    d = drop(a, "p2")
    assert "p2" not in d and sorted(c for v in d.values() for c in v) == sorted(cfg.names())
    f = tmp_path / "assignments.json"
    f.write_text((ROOT / "assignments.json").read_text())
    save(d, f)
    assert "p2" not in load(f) and "_comment" in __import__("json").loads(f.read_text())
