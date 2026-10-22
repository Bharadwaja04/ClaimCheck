# Usage: make test | demo | data-check | run OWNER=p1 SPLIT=dev TIER=1 LLM=vllm | score | table
PY ?= python3
OWNER ?= p1
SPLIT ?= dev
TIER ?= 3
LLM ?= mock
EXTRA ?=
REMOTE ?=
REF ?=
BRANCHES ?=
DATA ?= data/processed
export PYTHONPATH := src

test:
	$(PY) -m pytest -q

# full pipeline on the tiny hand-made fixtures with the mock LLM: proves your checkout works, needs no GPU/data
demo:
	rm -rf /tmp/cc_demo && $(PY) -m claimcheck.eval.harness --tier 1 --split dev --owner demo --llm mock \
	  --data-dir tests/fixtures --out /tmp/cc_demo --allow-unfrozen --retriever-override bm25
	$(PY) -m claimcheck.eval.score_claims --results /tmp/cc_demo --split dev --llm mock --data-dir tests/fixtures
	$(PY) -m claimcheck.eval.aggregate --results /tmp/cc_demo --split dev --data-dir tests/fixtures --out /tmp/cc_demo/summary --include-unfrozen
	@cat /tmp/cc_demo/summary_dev.md

# what is actually in the repo vs deadlines + who committed it.
#   make progress REMOTE=1                 fetch GitHub first, check main
#   make progress REMOTE=1 BRANCHES=1      also look at each person's <track>/work branch (merged vs branch-only)
#   make progress REMOTE=1 REF=origin/p2/work   check one branch without switching to it
progress:
	$(PY) -m claimcheck.progress $(if $(REMOTE),--remote,) $(if $(BRANCHES),--branches,) $(if $(REF),--ref $(REF),) $(EXTRA)

# refresh the Progress and Results blocks of README.md from the repo (then review and commit the change yourself)
readme-status:
	$(PY) -m claimcheck.progress --update-readme --authors-only

configs:
	$(PY) -c "from claimcheck import config as c; [print(d) for d in c.describe()]"

# run MY assigned configs (assignments.json) up to tier TIER; resumable - rerun the same command after a crash
run:
	$(PY) -m claimcheck.eval.harness --configs $$($(PY) -m claimcheck.assign $(OWNER) --tier $(TIER)) \
	  --split $(SPLIT) --owner $(OWNER) --llm $(LLM) --data-dir $(DATA) $(EXTRA)

score:
	$(PY) -m claimcheck.eval.score_claims --results results --split $(SPLIT) --llm $(LLM) --data-dir $(DATA)

table:
	$(PY) -m claimcheck.eval.aggregate --results results --split $(SPLIT) --data-dir $(DATA) --out results/summary
