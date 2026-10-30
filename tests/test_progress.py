import json
import shutil
import subprocess
import sys
import datetime as dt
from pathlib import Path

import pytest

from claimcheck import progress
from claimcheck.eval import harness
from claimcheck.eval.harness import dataset_hash

ROOT = Path(__file__).resolve().parent.parent


def _git(cwd, *a, env=None):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, env=env)


def _commit(repo, name, email, msg, files):
    for rel, text in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    _git(repo, "add", "-A")
    _git(repo, "-c", f"user.name={name}", "-c", f"user.email={email}", "commit", "-q", "-m", msg)


def test_every_milestone_is_well_formed():
    ms = json.loads((ROOT / "milestones.json").read_text())["milestones"]
    ids = [m["id"] for m in ms]
    assert len(ids) == len(set(ids))
    for m in ms:
        assert m["owner"] in progress.TRACKS and m["check"]["type"] in progress.CHECKS
        dt.date.fromisoformat(m["due"])
        assert dt.date.fromisoformat(m["due"]) <= dt.date(2026, 11, 19)


def test_file_and_rows_checks_and_overdue(tmp_path):
    ms = [{"id": "a", "owner": "p2", "title": "notes", "due": "2026-10-23", "check": {"type": "file", "path": "docs/N.md", "min_bytes": 10}},
          {"id": "b", "owner": "p2", "title": "labels", "due": "2026-10-29",
           "check": {"type": "rows", "path": "labels/c.csv", "column": "human_label", "allowed": ["supported", "unsupported"], "min_rows": 2}}]
    r = progress.evaluate(tmp_path, ms, dt.date(2026, 10, 24))
    assert [x["status"] for x in r] == ["OVERDUE", "OPEN"]       # a: past due, b: still has time
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/N.md").write_text("x")                                               # exists but nearly empty
    assert progress.evaluate(tmp_path, ms, dt.date(2026, 10, 24))[0]["status"] == "OVERDUE"
    (tmp_path / "docs/N.md").write_text("real content here")
    (tmp_path / "labels").mkdir()
    (tmp_path / "labels/c.csv").write_text("claim,human_label\nx,supported\ny,\nz,bogus\nw,unsupported\n")
    r = {x["id"]: x for x in progress.evaluate(tmp_path, ms, dt.date(2026, 10, 24))}
    assert r["a"]["status"] == "DONE" and r["b"]["status"] == "DONE" and "2/2" in r["b"]["detail"]


def test_results_check_needs_complete_runs_on_frozen_data(tmp_path, fixdir):
    d = tmp_path / "data/processed"
    shutil.copytree(fixdir, d)
    (tmp_path / "assignments.json").write_text(json.dumps({"p1": ["L0", "L1"]}))
    spec = [{"id": "r", "owner": "p1", "title": "L0 L1", "due": "2026-10-29", "check": {"type": "results", "split": "dev", "configs_of": "p1"}}]
    base = ["--configs", "L0,L1", "--split", "dev", "--owner", "t", "--llm", "mock", "--data-dir", str(d),
            "--out", str(tmp_path / "results"), "--retriever-override", "bm25"]
    harness.main(base + ["--allow-unfrozen"])                                              # dev runs before the freeze do not count
    assert progress.evaluate(tmp_path, spec, dt.date(2026, 10, 28))[0]["status"] == "OPEN"
    shutil.rmtree(tmp_path / "results")
    (d / "FROZEN.json").write_text(json.dumps({"dataset_hash": dataset_hash(d), "per_split": {"dev": 6}}))
    harness.main(base + ["--limit", "3"])                                                  # half finished: not done
    r = progress.evaluate(tmp_path, spec, dt.date(2026, 10, 28))[0]
    assert r["status"] == "OPEN" and "3/" in r["detail"]
    harness.main(base)                                                                     # resume: completes
    assert progress.evaluate(tmp_path, spec, dt.date(2026, 10, 28))[0]["status"] == "DONE"


def test_frozen_check_detects_edited_data(tmp_path, fixdir):
    d = tmp_path / "data/processed"
    shutil.copytree(fixdir, d)
    (d / "FROZEN.json").write_text(json.dumps({"dataset_hash": dataset_hash(d), "per_split": {"dev": 1, "test": 1, "sealed": 1}}))
    assert progress.chk_frozen(tmp_path, {})[0] is True
    (d / "queries.jsonl").write_text((d / "queries.jsonl").read_text() + "\n")
    ok, detail = progress.chk_frozen(tmp_path, {})
    assert not ok and "edited data after the freeze" in detail


def test_commit_authorship_flags_ai_unknown_and_cross_track(tmp_path):
    _git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "CODEOWNERS").write_text("data_scripts/ @p2\nsrc/claimcheck/verify.py @p3\n")
    team = [{"name": "Charan", "track": "p2", "match": ["charan"]}, {"name": "Narsing", "track": "p3", "match": ["narsing"]}]
    _commit(tmp_path, "Charan K", "charan@example.com", "catalog v0", {"data_scripts/02.py": "x"})
    _commit(tmp_path, "Charan K", "charan@example.com", "tweak verifier", {"src/claimcheck/verify.py": "y"})
    _commit(tmp_path, "Claude", "noreply@anthropic.com", "bot made this", {"docs/a.md": "z"})
    _commit(tmp_path, "Narsing R", "n@example.com", "prompt log\n\nCo-Authored-By: Claude <noreply@anthropic.com>", {"docs/PROMPT_LOG.md": "q"})
    _commit(tmp_path, "Stranger", "s@example.com", "who", {"docs/b.md": "r"})
    a = progress.analyze_commits(tmp_path, team)
    assert a["by_member"]["Charan"]["commits"] == 2 and a["by_member"]["Narsing"]["commits"] == 1
    assert [c["author"] for c in a["ai_identity"]] == ["Claude"]
    assert len(a["ai_trailer"]) == 1 and a["ai_trailer"][0]["author"] == "Narsing R"       # disclosed help, human committer: info only
    assert list(a["unknown"]) == ["Stranger <s@example.com>"]
    assert a["cross"] and a["cross"][0]["member"] == "Charan" and "src/claimcheck/verify.py" in a["cross"][0]["files"]
    assert progress.main(["--root", str(tmp_path), "--authors-only", "--strict"]) == 1     # CI would fail on the AI identity


def test_sync_report_not_a_repo_and_unpushed(tmp_path):
    assert "NOT A GIT REPOSITORY" in progress.sync_report(tmp_path, False)[0]
    _git(tmp_path, "init", "-q", "-b", "main")
    _commit(tmp_path, "A", "a@x.com", "m", {"f": "1"})
    assert any("origin/main" in s for s in progress.sync_report(tmp_path, False))


def test_report_renders_outside_a_git_repo(tmp_path, capsys):
    shutil.copy(ROOT / "milestones.json", tmp_path / "milestones.json")
    assert progress.main(["--root", str(tmp_path), "--as-of", "2026-10-24", "--strict"]) == 1     # overdue items fail --strict
    out = capsys.readouterr().out
    assert "NOT A GIT REPOSITORY" in out and "OVERDUE" in out and "No commits found" in out


def test_branches_report_merged_vs_branch_only(tmp_path):
    _git(tmp_path, "init", "-q", "-b", "main")
    ms = [{"id": "n", "owner": "p2", "title": "notes", "due": "2026-10-23", "check": {"type": "file", "path": "docs/N.md", "min_bytes": 5}},
          {"id": "h", "owner": "p2", "title": "handcheck", "due": "2026-10-26", "check": {"type": "file", "path": "docs/H.md", "min_bytes": 5}},
          {"id": "x", "owner": "p2", "title": "other", "due": "2026-10-27", "check": {"type": "file", "path": "docs/X.md", "min_bytes": 5}}]
    (tmp_path / "milestones.json").write_text(json.dumps({"milestones": ms}))
    (tmp_path / "team.json").write_text(json.dumps({"members": [{"name": "Charan", "track": "p2", "match": ["charan"]}]}))
    _commit(tmp_path, "Bharadwaj", "b@x.com", "base", {"docs/N.md": "notes!"})                  # merged to main
    _git(tmp_path, "checkout", "-q", "-b", "p2/work")
    _commit(tmp_path, "Charan", "charan@x.com", "handcheck", {"docs/H.md": "handcheck"})           # only on the work branch
    _git(tmp_path, "checkout", "-q", "main")
    rows = {r["id"]: r for r in progress.evaluate_branches(tmp_path, ms, dt.date(2026, 10, 24))}
    assert rows["n"]["status"] == "DONE" and rows["n"]["where"] == "merged to main"
    assert rows["h"]["status"] == "DONE" and "p2/work only" in rows["h"]["where"]
    assert rows["x"]["status"] == "OVERDUE" or rows["x"]["status"] == "OPEN"
    assert rows["x"]["where"].startswith("not done")
    a = progress.analyze_commits(tmp_path, progress.load_team(tmp_path), all_refs=True)
    assert a["by_member"]["Charan"]["commits"] == 1                                              # visible although unmerged
    # --ref reads one branch without switching to it and leaves the checkout untouched
    assert progress.main(["--root", str(tmp_path), "--ref", "p2/work", "--owner", "p2", "--as-of", "2026-10-24"]) == 0
    assert _git_out(tmp_path, "rev-parse", "--abbrev-ref", "HEAD") == "main"


def _git_out(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.mark.skipif(sys.platform == "win32" or shutil.which("bash") is None, reason="launch.sh needs bash (Linux/macOS)")
def test_launch_script_pushes_main_and_each_persons_branch(tmp_path):
    import os
    work = tmp_path / "work"
    shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache"))
    bare = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    home = tmp_path / "home"
    home.mkdir()
    (home / ".gitconfig").write_text("[user]\n\tname = Lead Person\n\temail = lead@example.com\n")
    env = {**os.environ, "HOME": str(home), "SKIP_TESTS": "1"}
    r = subprocess.run(["bash", "scripts/launch.sh", str(bare)], cwd=work, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    heads = _git_out(bare, "for-each-ref", "--format=%(refname:short)", "refs/heads").split()
    assert sorted(heads) == ["main", "p1/work", "p2/work", "p3/work"]
    assert _git_out(bare, "log", "-1", "--format=%an <%ae>", "main") == "Lead Person <lead@example.com>"
    # a teammate clones, and the lead's progress check can read their branch from the remote
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", str(bare), str(clone)], check=True, env=env)
    assert progress.main(["--root", str(clone), "--branches", "--as-of", "2026-10-22", "--authors-only"]) == 0


def test_set_team_swaps_tracks_in_team_json_and_codeowners_together(tmp_path):
    """Hermetic: builds its own team.json/CODEOWNERS, so it passes whatever state the real files are in (e.g. after the lead ran set_team)."""
    import sys
    work = tmp_path / "w"
    (work / "scripts").mkdir(parents=True)
    shutil.copy(ROOT / "scripts/set_team.py", work / "scripts/set_team.py")
    (work / "team.json").write_text(json.dumps({"members": [
        {"name": "Lead", "track": "p1", "match": ["lead"], "github": ""},
        {"name": "Charan", "track": "p2", "match": ["charan"], "github": "CharanTeja2232"},
        {"name": "Narsing", "track": "p3", "match": ["narsing"], "github": "narsing64"}]}))
    (work / "CODEOWNERS").write_text("# comment @p1\nsrc/a.py                 @p1 @p2 @p3\npipeline.py             @p1\ndata_scripts/           @p2\nverify.py               @p3\n")
    run = lambda *a: subprocess.run([sys.executable, "scripts/set_team.py", *a], cwd=work, check=True, capture_output=True, text=True).stdout
    run("--p1", "lead1", "--p2", "CharanTeja2232", "--p3", "narsing64")
    co = (work / "CODEOWNERS").read_text()
    assert "pipeline.py             @lead1" in co and "data_scripts/           @CharanTeja2232" in co and "# comment @p1" in co
    assert "src/a.py                 @lead1 @CharanTeja2232 @narsing64" in co
    run("--p2", "narsing64", "--p3", "CharanTeja2232")                                           # swap
    co = (work / "CODEOWNERS").read_text()
    assert "data_scripts/           @narsing64" in co and "verify.py               @CharanTeja2232" in co
    tracks = {m["name"]: m["track"] for m in json.loads((work / "team.json").read_text())["members"]}
    assert tracks == {"Lead": "p1", "Charan": "p3", "Narsing": "p2"}
    run("--p1", "lead1")                                                                          # re-running with the same handle is fine
    r = subprocess.run([sys.executable, "scripts/set_team.py", "--p2", "narsing64", "--p3", "narsing64"], cwd=work, capture_output=True, text=True)
    assert r.returncode != 0                                                                      # one person cannot hold two tracks


def test_update_readme_rewrites_only_the_marked_blocks(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text("# X\nkeep me\n<!-- RESULTS:START -->\nold\n<!-- RESULTS:END -->\nmiddle\n<!-- PROGRESS:START -->\nold\n<!-- PROGRESS:END -->\nend\n")
    ms = [{"id": "a", "owner": "p2", "title": "notes", "due": "2026-10-23", "check": {"type": "file", "path": "N.md", "min_bytes": 3}}]
    (tmp_path / "milestones.json").write_text(json.dumps({"milestones": ms}))
    (tmp_path / "team.json").write_text(json.dumps({"members": [{"name": "Charan", "track": "p2", "match": ["c"]}]}))
    assert progress.main(["--root", str(tmp_path), "--update-readme", "--authors-only", "--as-of", "2026-10-25"]) == 0
    t = readme.read_text()
    assert "keep me" in t and "middle" in t and t.endswith("end\n") and "old" not in t
    assert "| Charan (P2) | notes | 2026-10-23 | open |" in t or "overdue" in t
    (tmp_path / "N.md").write_text("done!")
    (tmp_path / "results").mkdir()
    (tmp_path / "results/summary_dev.md").write_text("| cfg | vsr |\n|---|---|\n| L0 | 0.1 |")
    progress.main(["--root", str(tmp_path), "--update-readme", "--authors-only", "--as-of", "2026-10-25"])
    t = readme.read_text()
    assert "| Charan (P2) | notes | 2026-10-23 | done |" in t and "| L0: plain model | 0.1 |" in t and "not final" in t
    progress.main(["--root", str(tmp_path), "--update-readme", "--authors-only", "--as-of", "2026-10-25"])  # idempotent
    assert readme.read_text() == t
