"""Who runs which config.

    python -m claimcheck.assign p1 [--tier 1]          print p1's configs (used by `make run`)
    python -m claimcheck.assign --show                  table of owners -> configs (+ counts)
    python -m claimcheck.assign --move F-V --to p3      hand one config to someone else
    python -m claimcheck.assign --drop p2               a teammate leaves: spread their configs over the others, balanced by call-units
Moves rewrite assignments.json (commit it: lead only, see CODEOWNERS). Results already produced are never lost: the
aggregator merges every owner's file per config, so a config can also be finished by a different person (see PLAN.md section 15).
"""
import argparse
import json
from pathlib import Path

from . import config as cfg

# rough LLM calls per run (PLAN.md section 8); only used to balance --drop
WEIGHT = {"L0": 1, "L1": 2, "L2": 2, "L3": 2, "L4": 9, "L5": 11, "L6": 13, "L7": 15, "L8": 17,
          "F-C": 17, "F-R": 9, "F-V": 15, "F-A": 14, "F-M": 15, "F-O": 15, "F-X": 15,
          "S-R": 2, "S-RV": 8, "S-M": 4, "S-O": 4, "F-BM25": 17}


def _raw(path) -> dict:
    return json.loads(Path(path).read_text())


def load(path="assignments.json") -> dict:
    return {k: v for k, v in _raw(path).items() if not k.startswith("_")}


def configs_for(owner: str, tier_max: int = 3, path="assignments.json") -> list:
    mine = load(path)[owner]
    return [c for c in mine if c in cfg.names(tier_max)]


def save(assign: dict, path="assignments.json") -> None:
    raw = _raw(path)
    out = {k: v for k, v in raw.items() if k.startswith("_")}
    out.update(assign)
    Path(path).write_text(json.dumps(out, indent=2) + "\n")


def move(assign: dict, config: str, to: str) -> dict:
    cfg.get(config)
    if to not in assign:
        raise SystemExit(f"unknown owner {to!r}; owners: {sorted(assign)}")
    new = {o: [c for c in cs if c != config] for o, cs in assign.items()}
    new[to].append(config)
    return new


def drop(assign: dict, owner: str) -> dict:
    if owner not in assign:
        raise SystemExit(f"unknown owner {owner!r}; owners: {sorted(assign)}")
    rest = {o: list(cs) for o, cs in assign.items() if o != owner}
    if not rest:
        raise SystemExit("cannot drop the last owner")
    load_ = {o: sum(WEIGHT.get(c, 10) for c in cs) for o, cs in rest.items()}
    for c in sorted(assign[owner], key=lambda c: -WEIGHT.get(c, 10)):
        o = min(load_, key=load_.get)
        rest[o].append(c)
        load_[o] += WEIGHT.get(c, 10)
    return rest


def show(assign: dict) -> str:
    return "\n".join(f"{o}: {len(cs):2d} configs, ~{sum(WEIGHT.get(c, 10) for c in cs):3d} call-units  {' '.join(cs)}"
                     for o, cs in assign.items())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("owner", nargs="?")
    ap.add_argument("--tier", type=int, default=3)
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--move")
    ap.add_argument("--to")
    ap.add_argument("--drop")
    ap.add_argument("--file", default="assignments.json")
    a = ap.parse_args()
    if a.move:
        if not a.to:
            raise SystemExit("--move needs --to OWNER")
        new = move(load(a.file), a.move, a.to)
        save(new, a.file)
        print(show(new))
    elif a.drop:
        new = drop(load(a.file), a.drop)
        save(new, a.file)
        print(show(new))
    elif a.show:
        print(show(load(a.file)))
    elif a.owner:
        print(",".join(configs_for(a.owner, a.tier, a.file)))
    else:
        ap.error("give an owner, --show, --move or --drop")
