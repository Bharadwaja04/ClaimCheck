#!/usr/bin/env python3
"""Lead only. Fill / change who is P1, P2, P3 in team.json AND CODEOWNERS in one go (so they never disagree).

    python3 scripts/set_team.py --p1 YOUR_HANDLE --p2 CharanTeja2232 --p3 narsing64
    python3 scripts/set_team.py --p2 narsing64 --p3 CharanTeja2232        # swap two people later
Handles must already be in team.json (the `github` field); give --p1/--p2/--p3 as GitHub handles, with or without the @.
Run it BEFORE scripts/launch.sh; after launch, change tracks through a pull request (CODEOWNERS is a shared contract).
"""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(argv=None):
    ap = argparse.ArgumentParser()
    for t in ("p1", "p2", "p3"):
        ap.add_argument(f"--{t}", help=f"GitHub handle of the {t} owner")
    a = ap.parse_args(argv)
    tj = json.loads((ROOT / "team.json").read_text())
    members = tj["members"]
    old = {m["track"]: "@" + m["github"].lstrip("@") if m.get("github") else f"@{m['track']}" for m in members if m.get("track")}
    for m in members:
        m["github"] = m.get("github", "").lstrip("@")
    by_handle = {m["github"].lower(): m for m in members if m["github"]}
    new = dict(old)
    for t in ("p1", "p2", "p3"):
        h = getattr(a, t)
        if not h:
            continue
        h = h.lstrip("@")
        m = by_handle.get(h.lower())
        if m is None:                                    # a handle not yet in team.json: attach it to the unassigned/placeholder member of that track
            cand = [x for x in members if x.get("track") == t and not x["github"]]
            if not cand:
                raise SystemExit(f"{h} is not in team.json; add them to `members` first (or use the handle of an existing member)")
            m = cand[0]
            m["github"] = h
        m["track"] = t
        new[t] = "@" + h
    seen = {}
    for t, h in new.items():
        if h in seen:
            raise SystemExit(f"{h} would be both {seen[h]} and {t}")
        seen[h] = t
    for m in members:                                    # a person moved out of a track must not keep it
        if m["track"] and new.get(m["track"], "").lstrip("@").lower() != m["github"].lower() and m["github"]:
            m["track"] = next((t for t, h in new.items() if h.lstrip("@").lower() == m["github"].lower()), None)
    (ROOT / "team.json").write_text(json.dumps(tj, indent=2) + "\n")
    co = ROOT / "CODEOWNERS"
    text = co.read_text()
    # old handle -> track -> new handle, token by token on non-comment lines
    old_rev = {f"@{t}": t for t in ("p1", "p2", "p3")}          # placeholders ...
    old_rev.update({h: t for t, h in old.items()})                      # ... and handles written by an earlier run
    out = []
    for line in text.splitlines():
        if line.lstrip().startswith("#") or not line.strip():
            out.append(line)
            continue
        out.append(re.sub(r"@[\w-]+", lambda mo: new.get(old_rev.get(mo.group(0), ""), mo.group(0)), line))
    co.write_text("\n".join(out) + "\n")
    for t in ("p1", "p2", "p3"):
        who = next((m["name"] for m in members if m["track"] == t), "?")
        print(f"{t}: {new.get(t, '?')}  ({who})")


if __name__ == "__main__":
    main()
