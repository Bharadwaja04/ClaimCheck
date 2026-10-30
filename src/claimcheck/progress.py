"""Has everyone actually delivered, and is it on GitHub?   (OWNER: P1, the lead)

    git pull && python -m claimcheck.progress --remote          # what GitHub has, per person, vs the deadlines
    python -m claimcheck.progress --owner p2 --as-of 2026-10-29
    python -m claimcheck.progress --strict                      # exit 1 if anything is overdue or an AI/bot made a commit (CI)

It reads the REPOSITORY (the checked-out branch), not anybody's laptop or Kaggle session: work that is not committed and pushed
does not exist for this tool. Three things are reported:
  1. SYNC     - are you looking at origin/main? (dirty tree / behind / ahead are called out)
  2. MILESTONES - milestones.json: each deliverable with its due date and an automatic check (file exists, results complete on
                  FROZEN data, labels filled, ...). DONE / OPEN / OVERDUE.
  (--branches / --ref: also reads the people's own branches, without checking them out)
  3. AUTHORS  - who committed what (team.json maps names to tracks); flags commits whose author/committer is an AI or bot identity,
                commits that touch another track's files, and unknown authors. AI co-author trailers are listed (disclosure is fine).
Honest limit: git cannot prove who TYPED the code. It proves who committed it, from which identity, and that the evidence
(results, manifests, labels, docs) is in the repository. Ask each person to walk you through their diff at the mid-review.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import datetime as dt
import fnmatch
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .assign import configs_for
from .data_io import load_queries, read_jsonl
from .eval import aggregate
from .eval.harness import DATA_FILES, dataset_hash

AI_IDENTITY = re.compile(r"claude|anthropic|\[bot\]|\bbot\b|copilot|chatgpt|openai|gemini|noreply@anthropic", re.I)
AI_TRAILER = re.compile(r"co-authored-by:.*(claude|anthropic|copilot|chatgpt|openai|gemini)|generated with .*claude", re.I)
TRACKS = ("p1", "p2", "p3")


# ---------------------------------------------------------------- git helpers
def git(root: Path, *args: str):
    try:
        r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def sync_report(root: Path, remote: bool) -> list[str]:
    """Lines describing how far the checkout is from GitHub. Empty list = in sync."""
    if git(root, "rev-parse", "--is-inside-work-tree") is None:
        return ["NOT A GIT REPOSITORY: nothing here can be checked against GitHub."]
    out = []
    branch = (git(root, "rev-parse", "--abbrev-ref", "HEAD") or "?").strip()
    if remote:
        if git(root, "fetch", "--quiet", "origin") is None:
            out.append("could not `git fetch origin` (no remote or no network): showing the last fetched state")
    if git(root, "rev-parse", "--verify", "--quiet", "origin/main") is None:
        out.append("no origin/main known: add the GitHub remote (`git remote add origin <url>`) and push")
    else:
        counts = (git(root, "rev-list", "--left-right", "--count", "HEAD...origin/main") or "0 0").split()
        ahead, behind = int(counts[0]), int(counts[1])
        if behind:
            out.append(f"you are {behind} commit(s) BEHIND origin/main: `git pull` first, or you are reading old state")
        if ahead:
            out.append(f"you are {ahead} commit(s) AHEAD of origin/main: those are NOT on GitHub yet")
        if branch != "main":
            out.append(f"on branch '{branch}', not main: this shows that branch, not what has been merged")
    if (git(root, "status", "--porcelain") or "").strip():
        out.append("working tree has uncommitted changes: files you see may not be committed by anyone")
    return out


# ---------------------------------------------------------------- team and ownership
def load_team(root: Path) -> list[dict]:
    p = root / "team.json"
    return json.loads(p.read_text())["members"] if p.exists() else []


def member_for(team: list[dict], name: str, email: str):
    key = f"{name} {email}".lower()
    for m in team:
        if any(tok.lower() in key for tok in m.get("match", [])):
            return m
    return None


def codeowners(root: Path) -> list[tuple[str, list[str]]]:
    p = root / "CODEOWNERS"
    rules = []
    if p.exists():
        for line in p.read_text().splitlines():
            line = line.split("#")[0].strip()
            if line:
                parts = line.split()
                rules.append((parts[0].lstrip("/"), parts[1:]))
    return rules


def tracks_owning(path: str, rules, team: list[dict]) -> set[str]:
    owners: list[str] = []
    for pat, who in rules:                      # last matching rule wins (GitHub semantics)
        if path == pat or (pat.endswith("/") and path.startswith(pat)) or fnmatch.fnmatch(path, pat):
            owners = who
    res = set()
    for h in owners:
        h = h.lstrip("@")
        if h in TRACKS:
            res.add(h)
        else:
            for m in team:
                if m.get("github", "").lstrip("@") == h and m.get("track"):
                    res.add(m["track"])
    return res


def analyze_commits(root: Path, team: list[dict], since: str | None = None, all_refs: bool = False) -> dict:
    fmt = "%x1e%H%x1f%an%x1f%ae%x1f%cn%x1f%ce%x1f%aI%x1f%s%x1f%B%x1d"
    args = ["log", "--name-only", f"--format={fmt}"]
    if all_refs:                                  # every branch on GitHub (as last fetched) plus local ones
        args += ["--branches", "--remotes", "HEAD"]
    if since:
        args.append(f"--since={since}")
    raw = git(root, *args)
    if raw is None:
        return {"commits": [], "by_member": {}, "ai_identity": [], "ai_trailer": [], "unknown": {}, "cross": []}
    rules = codeowners(root)
    commits, by, ai_id, ai_tr, unknown, cross = [], {}, [], [], {}, []
    for chunk in raw.split("\x1e")[1:]:
        head, _, files_txt = chunk.partition("\x1d")
        sha, an, ae, cn, ce, when, subj, body = (head.split("\x1f") + [""] * 8)[:8]
        files = [f for f in files_txt.split("\n") if f.strip()]
        m = member_for(team, an, ae)
        c = {"sha": sha[:8], "author": an, "email": ae, "when": when[:10], "subject": subj, "files": files,
             "member": m["name"] if m else None, "track": (m or {}).get("track")}
        commits.append(c)
        is_ai = bool(AI_IDENTITY.search(f"{an} {ae} {cn} {ce}"))
        if is_ai:
            ai_id.append(c)
        if AI_TRAILER.search(body):
            ai_tr.append(c)
        if m is None:
            if not is_ai:                                     # an AI identity is reported once, as such
                unknown.setdefault(f"{an} <{ae}>", []).append(c["sha"])
            continue
        d = by.setdefault(m["name"], {"track": m.get("track"), "commits": 0, "last": "", "files": set()})
        d["commits"] += 1
        d["last"] = max(d["last"], c["when"])
        d["files"].update(files)
        if m.get("track") and m["track"] != "p1":             # the lead integrates, so cross-track edits by P1 are normal
            other = sorted({f for f in files if (o := tracks_owning(f, rules, team)) and m["track"] not in o})
            if other:
                cross.append({"sha": c["sha"], "member": m["name"], "files": other[:5]})
    return {"commits": commits, "by_member": by, "ai_identity": ai_id, "ai_trailer": ai_tr, "unknown": unknown, "cross": cross}


# ---------------------------------------------------------------- reading a branch without switching to it
@contextlib.contextmanager
def worktree(root: Path, ref: str):
    """Temporary checkout of `ref` (e.g. origin/p2/work) so a teammate's branch can be checked without touching yours."""
    d = tempfile.mkdtemp(prefix="cc_wt_")
    ok = git(root, "worktree", "add", "--detach", "--quiet", d, ref) is not None
    try:
        yield Path(d) if ok else None
    finally:
        if ok:
            git(root, "worktree", "remove", "--force", d)
        shutil.rmtree(d, ignore_errors=True)


def branch_ref(root: Path, owner: str):
    for cand in (f"origin/{owner}/work", f"{owner}/work"):
        if git(root, "rev-parse", "--verify", "--quiet", cand) is not None:
            return cand
    return None


def evaluate_branches(root: Path, milestones: list[dict], as_of: dt.date, owner: str | None = None) -> list[dict]:
    """Per milestone: done on the checked-out branch (merged) / done only on the person's work branch / not done."""
    merged = {r["id"]: r for r in evaluate(root, milestones, as_of, owner)}
    out = []
    for o in sorted({m["owner"] for m in milestones if not owner or m["owner"] == owner}):
        mine = [m for m in milestones if m["owner"] == o]
        ref = branch_ref(root, o)
        on_branch = {}
        if ref:
            with worktree(root, ref) as wt:
                if wt is not None:
                    on_branch = {r["id"]: r for r in evaluate(wt, mine, as_of, o)}
        for m in mine:
            r = merged[m["id"]]
            b = on_branch.get(m["id"])
            if r["status"] == "DONE":
                r = {**r, "where": "merged to main"}
            elif b and b["status"] == "DONE":
                r = {**b, "status": "DONE", "where": f"{ref} only (not merged)"}
            else:
                r = {**(b or r), "where": f"not done ({ref or 'no work branch on GitHub'})"}
            out.append(r)
    return sorted(out, key=lambda r: (r["owner"], r["due"], r["id"]))


# ---------------------------------------------------------------- milestone checks
def _glob(root: Path, pattern: str) -> list[Path]:
    return sorted(p for p in root.glob(pattern) if p.is_file())


def chk_file(root, spec):
    files = _glob(root, spec["path"])
    if not files:
        return False, f"missing: {spec['path']}"
    big = [f for f in files if f.stat().st_size >= spec.get("min_bytes", 1)]
    if not big:
        return False, f"{spec['path']} exists but is nearly empty (< {spec.get('min_bytes', 1)} bytes)"
    needle = spec.get("contains")
    if needle and not any(needle.lower() in f.read_text(errors="ignore").lower() for f in big):
        return False, f"{spec['path']} does not mention '{needle}'"
    return True, f"{big[0].relative_to(root)} ({big[0].stat().st_size} bytes)"


def chk_frozen(root, spec):
    d = root / "data/processed"
    fz = d / "FROZEN.json"
    if not fz.exists():
        return False, "data/processed/FROZEN.json not committed"
    info = json.loads(fz.read_text())
    per = info.get("per_split", {})
    lacking = [s for s in ("dev", "test", "sealed") if not per.get(s)]
    if lacking:
        return False, f"FROZEN.json has no queries for split(s): {', '.join(lacking)}"
    if all((d / f).exists() for f in DATA_FILES if f in ("listings.jsonl", "reviews.jsonl", "queries.jsonl")):
        cur = dataset_hash(d)
        if cur != info["dataset_hash"]:
            return False, f"data does not match FROZEN.json ({cur} != {info['dataset_hash']}): someone edited data after the freeze"
        return True, f"frozen {info['dataset_hash']}, hash verified; queries per split {per}"
    return True, f"frozen {info['dataset_hash']}; hash not verified here (listings/reviews live in the Kaggle dataset, not git); {per}"


def chk_results(root, spec):
    split = spec["split"]
    try:
        qs = load_queries(root / "data/processed", split)
    except Exception:
        qs = []
    if not qs:
        return False, f"no '{split}' queries in data/processed (data not frozen/committed yet)"
    configs = spec.get("configs")
    if not configs:
        configs = configs_for(spec["configs_of"], spec.get("tier", 3), root / "assignments.json")
    with contextlib.redirect_stdout(io.StringIO()):          # load_runs prints 'skip ...' lines
        runs = aggregate.load_runs(root / "results", split)    # unfrozen runs are excluded here, on purpose
    want = {q.query_id for q in qs}
    short = []
    for c in configs:
        have = len(set(runs.get(c, {})) & want)
        if have < len(want):
            short.append(f"{c} {have}/{len(want)}")
    if short:
        return False, f"{split}: incomplete on frozen data: {', '.join(short)}"
    return True, f"{split}: {', '.join(configs)} complete ({len(want)} queries each, frozen data)"


def chk_rows(root, spec):
    files = _glob(root, spec["path"])
    if not files:
        return False, f"missing: {spec['path']}"
    f = files[0]
    n = 0
    if f.suffix == ".csv":
        with f.open(newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                v = (row.get(spec["column"]) or "").strip().lower() if spec.get("column") else "x"
                if v and (not spec.get("allowed") or v in spec["allowed"]):
                    n += 1
    else:
        n = len(read_jsonl(f))
    need = spec["min_rows"]
    return (n >= need), f"{f.name}: {n}/{need} usable rows"


CHECKS = {"file": chk_file, "frozen": chk_frozen, "results": chk_results, "rows": chk_rows}


def evaluate(root: Path, milestones: list[dict], as_of: dt.date, owner: str | None = None) -> list[dict]:
    rows = []
    for m in milestones:
        if owner and m["owner"] != owner:
            continue
        try:
            ok, detail = CHECKS[m["check"]["type"]](root, m["check"])
        except Exception as e:                                    # a broken check must never look like 'done'
            ok, detail = False, f"check crashed: {type(e).__name__}: {e}"
        due = dt.date.fromisoformat(m["due"])
        status = "DONE" if ok else ("OVERDUE" if as_of > due else "OPEN")
        rows.append({**{k: m[k] for k in ("id", "owner", "title", "due")}, "status": status, "detail": detail,
                     "days": (due - as_of).days})
    return sorted(rows, key=lambda r: (r["owner"], r["due"], r["id"]))


# ---------------------------------------------------------------- README status block
def _replace_block(text: str, name: str, body: str) -> str:
    pat = re.compile(rf"(<!-- {name}:START -->\n).*?(\n<!-- {name}:END -->)", re.S)
    if not pat.search(text):
        raise SystemExit(f"README.md has no <!-- {name}:START --> ... <!-- {name}:END --> block")
    return pat.sub(lambda m: m.group(1) + body.rstrip("\n") + m.group(2), text)


# Plain-English names for the README (people outside the team do not know the short codes)
PLAIN = {
    "L0": "plain model", "L1": "plus search tool", "L2": "plus constraint filter", "L3": "plus review evidence",
    "L4": "plus claim checking", "L5": "plus aspect summary", "L6": "plus taste memory", "L7": "plus clarifying question",
    "L8": "full system", "F-C": "full system without constraint filter", "F-R": "full system without review evidence",
    "F-V": "full system without claim checking", "F-A": "full system without aspect summary",
    "F-M": "full system without taste memory", "F-O": "full system without clarifying question",
    "F-X": "full system without trade-off note", "F-BM25": "full system with keyword search",
    "S-R": "plain model plus search and review evidence", "S-RV": "plain model plus search, reviews and claim checking",
    "S-M": "plain model plus search and taste memory", "S-O": "plain model plus search and clarifying question",
}
_PLAIN_RE = re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, PLAIN), key=len, reverse=True)) + r")(?![\w-])")


def plain(text: str) -> str:
    """'L2' -> "L2: plus constraint filter"; also 'tier-1' -> 'first-stage'. Only used for the README."""
    text = _PLAIN_RE.sub(lambda m: f"{m.group(1)}: {PLAIN[m.group(1)]}", text)
    return text.replace("tier-1 configs", "first-stage runs").replace("configs", "runs")


def update_readme(root: Path, rows: list[dict], team: list[dict], as_of: dt.date) -> None:
    """Rewrite the PROGRESS and RESULTS blocks of README.md from the repository state (what is on the checked-out branch)."""
    names = {m.get("track"): m["name"] for m in team if m.get("track")}
    mark = {"DONE": "done", "OPEN": "open", "OVERDUE": "overdue"}
    lines = [f"Generated {as_of} from the repository (`make progress`). Only what is merged and committed counts.", "",
             "| Owner | Milestone | Due | Status |", "|---|---|---|---|"]
    for r in rows:
        who = f"{names.get(r['owner'], r['owner'])} ({r['owner'].upper()})"
        lines.append(f"| {who} | {plain(r['title'])} | {r['due']} | {mark[r['status']]} |")
    n = {k: sum(r["status"] == k for r in rows) for k in mark}
    lines += ["", f"{n['DONE']} of {len(rows)} milestones done, {n['OVERDUE']} overdue."]
    res = ["No official results yet. Tables appear here once runs on the frozen dataset are scored (`make table`)."]
    for split, label in (("test", "Test split"), ("dev", "Dev split (development numbers, not final)")):
        f = root / "results" / f"summary_{split}.md"
        if f.exists() and f.read_text().strip():
            res = [f"**{label}.** Same questions for every configuration; see `PLAN.md` section 6 for the metric definitions.", "", plain(f.read_text().strip())]
            break
    readme = root / "README.md"
    text = readme.read_text()
    text = _replace_block(text, "PROGRESS", "\n".join(lines))
    text = _replace_block(text, "RESULTS", "\n".join(res))
    readme.write_text(text)


# ---------------------------------------------------------------- report
def render(sync, rows, authors, team, as_of) -> str:
    names = {m.get("track"): m["name"] for m in team if m.get("track")}
    L = [f"# Progress as of {as_of} (what is in the repository)", ""]
    L.append("## 1. Sync with GitHub")
    L += [f"- {s}" for s in sync] or ["- checkout matches origin/main, clean tree"]
    where = any("where" in r for r in rows)
    L += ["", "## 2. Milestones", "", "| Owner | Milestone | Due | Status | " + ("Where | " if where else "") + "Evidence / what is missing |",
          "|---|---|---|---|" + ("---|" if where else "") + "---|"]
    for r in rows:
        who = f"{r['owner']} ({names[r['owner']]})" if r["owner"] in names else r["owner"]
        due = f"{r['due']} ({r['days']:+d}d)"
        L.append(f"| {who} | {r['title']} | {due} | **{r['status']}** | " + (f"{r.get('where', '')} | " if where else "") + f"{r['detail']} |")
    n = {s: sum(r["status"] == s for r in rows) for s in ("DONE", "OPEN", "OVERDUE")}
    L += ["", f"Totals: {n['DONE']} done, {n['OPEN']} open, {n['OVERDUE']} overdue.", "", "## 3. Who committed what", ""]
    if not authors["commits"]:
        L.append("No commits found (not a git repository, or empty history).")
    else:
        L += ["| Person | Track | Commits | Last commit | Files touched |", "|---|---|---|---|---|"]
        for name, d in sorted(authors["by_member"].items()):
            L.append(f"| {name} | {d['track'] or 'unassigned'} | {d['commits']} | {d['last']} | {len(d['files'])} |")
        silent = [m["name"] for m in team if m["name"] not in authors["by_member"]]
        if silent:
            L.append(f"\nNo commits at all from: {', '.join(silent)}. Either nothing is pushed yet, or their git identity does not match `team.json` (`git config user.name/user.email`).")
    for who, shas in authors["unknown"].items():
        L.append(f"\n- UNKNOWN AUTHOR {who}: commits {', '.join(shas[:6])}. Add them to `team.json` or ask who this is.")
    for c in authors["ai_identity"]:
        L.append(f"\n- AI/BOT IDENTITY as author or committer: {c['sha']} by {c['author']} <{c['email']}> '{c['subject']}'. "
                 "Commits must be made by the teammate from their own account.")
    if authors["ai_trailer"]:
        L.append(f"\n- {len(authors['ai_trailer'])} commit(s) carry an AI co-author trailer (disclosure of tool help; the human still commits): "
                 + ", ".join(c["sha"] for c in authors["ai_trailer"][:8]))
    for c in authors["cross"]:
        L.append(f"\n- {c['member']} edited another track's files in {c['sha']}: {', '.join(c['files'])}. Check the PR had that owner's review.")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=".")
    ap.add_argument("--owner", choices=TRACKS)
    ap.add_argument("--as-of", default=None, help="YYYY-MM-DD (default today)")
    ap.add_argument("--remote", action="store_true", help="git fetch origin first")
    ap.add_argument("--strict", action="store_true", help="exit 1 on any OVERDUE milestone or AI/bot identity")
    ap.add_argument("--ref", help="check this branch instead of the checked-out one, e.g. origin/p2/work (no checkout needed)")
    ap.add_argument("--branches", action="store_true",
                    help="for each person look at origin/<track>/work too: merged to main vs only on their branch vs not done")
    ap.add_argument("--update-readme", action="store_true",
                    help="rewrite the PROGRESS and RESULTS blocks in README.md from the repo state (commit the change yourself)")
    ap.add_argument("--authors-only", action="store_true", help="skip milestones (used in CI)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    as_of = dt.date.fromisoformat(a.as_of) if a.as_of else dt.date.today()
    team = load_team(root)
    sync = sync_report(root, a.remote)
    ms = json.loads((root / "milestones.json").read_text())["milestones"] if (root / "milestones.json").exists() else []
    if a.authors_only:
        rows = []
    elif a.branches:
        rows = evaluate_branches(root, ms, as_of, a.owner)
    elif a.ref:
        with worktree(root, a.ref) as wt:
            if wt is None:
                raise SystemExit(f"cannot read {a.ref}: `git fetch origin` first, or check the branch name")
            rows = [{**r, "where": a.ref} for r in evaluate(wt, ms, as_of, a.owner)]
    else:
        rows = evaluate(root, ms, as_of, a.owner)
    if a.update_readme:
        update_readme(root, evaluate(root, ms, as_of), team, as_of)
        print("README.md updated (PROGRESS and RESULTS blocks). Review the diff, then commit it yourself.")
    authors = analyze_commits(root, team, all_refs=a.branches or bool(a.ref))
    if a.json:
        authors2 = {**authors, "by_member": {k: {**v, "files": sorted(v["files"])} for k, v in authors["by_member"].items()}}
        print(json.dumps({"sync": sync, "milestones": rows, "authors": authors2}, indent=2))
    else:
        print(render(sync, rows, authors, team, as_of))
    bad = any(r["status"] == "OVERDUE" for r in rows) or bool(authors["ai_identity"])
    return 1 if (a.strict and bad) else 0


if __name__ == "__main__":
    sys.exit(main())
