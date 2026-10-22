#!/usr/bin/env bash
# Lead only, once.  Usage:  scripts/launch.sh git@github.com:YOU/claimcheck.git     (or the https URL)
# Makes the first commit AS YOU, pushes main, creates and pushes each person's own branch (p1/work p2/work p3/work).
# Before running: fill team.json and CODEOWNERS (docs/LAUNCH.md step 3), and create the EMPTY repo on GitHub.
set -euo pipefail
URL="${1:?usage: scripts/launch.sh <github repo url>}"
cd "$(dirname "$0")/.."
git config user.name >/dev/null && git config user.email >/dev/null || {
  echo 'Set your git identity first:  git config --global user.name "Your Name"; git config --global user.email "you@example.com"'; exit 1; }
grep -q '@p[123]' CODEOWNERS && echo "WARNING: CODEOWNERS still has @p1/@p2/@p3 placeholders; GitHub will not enforce reviews until they are real handles." >&2 || true
[ -n "${SKIP_TESTS:-}" ] || make test
[ -d .git ] || git init -q -b main
git add -A
git diff --cached --quiet || git commit -q -m "Initial ClaimCheck scaffold"
git remote get-url origin >/dev/null 2>&1 || git remote add origin "$URL"
git push -u origin main
for t in p1 p2 p3; do
  git branch "$t/work" main 2>/dev/null || true
  git push -u origin "$t/work"
done
git checkout -q p1/work
echo
echo "Done. main + p1/work p2/work p3/work are on GitHub. You are now on p1/work (your branch)."
echo "Next: protect main on GitHub, then send the launch message (docs/MESSAGES.md)."
