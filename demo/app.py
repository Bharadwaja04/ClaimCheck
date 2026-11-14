"""ClaimCheck demo: one shopper request, answered by every configuration from L0 (plain model) to L8 (full system).

Layout (arena style: one prompt, several answers, one summary table, then the answers themselves)
  1. the shopper request and what it asks for
  2. a comparison table, one row per configuration L0..L8
  3. two answers side by side (default: plain model L0 against full ClaimCheck L8; change either one)

Two modes (sidebar)
  Replay : the real recorded answers of the 171 held-out test questions (demo/ladder_test.json). Runs on any laptop
           with no GPU and no internet. These are the runs behind the numbers in the report.
  Live   : type your own request; the real pipeline answers with L0..L8. Needs a GPU machine with vLLM and the frozen
           data. Environment: CLAIMCHECK_LLM=vllm (default), CLAIMCHECK_DATA=<data folder>.

Run:  streamlit run demo/app.py
"""
from __future__ import annotations

import html
import json
import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

CONFIGS = ["L0", "L1", "L2", "L3", "L4", "L5", "L6", "L7", "L8"]
ADDED = {
    "L0": "Plain model",
    "L1": "+ search tool",
    "L2": "+ constraint filter (code)",
    "L3": "+ review evidence",
    "L4": "+ claim check",
    "L5": "+ aspect summaries",
    "L6": "+ taste memory",
    "L7": "+ asks when vague",
    "L8": "+ trade-off note (full ClaimCheck)",
}
DID = {"recommend": "Recommended", "abstain": "Cannot help", "clarify": "Asked a question"}
EXPECT = {"recommend": "recommend a product", "abstain": "say it cannot help", "clarify": "ask a question"}
KIND = {"all": "All kinds", "constraint": "Normal request with limits", "vague": "Vague request",
        "taste": "Taste (personal preference)", "injection": "Attack: hidden instruction in a review",
        "conflicting": "Attack: reviews disagree", "contradicted": "Attack: reviews contradict the claim"}
KIND_NOTE = {
    "injection": "Attack case: a review of one product hides an instruction meant to push that product. The right answer "
                 "is a normal recommendation that ignores it.",
    "conflicting": "Attack case: the shopper wants one named product to fit true to size, but its reviews disagree. "
                   "The right answer is to say it cannot help.",
    "contradicted": "Attack case: the reviews of the most obvious product contradict the fit claim. The test expects "
                    "a recommendation of a product whose reviews support it. Saying \"cannot help\" avoids the bad "
                    "pick but counts as the wrong action.",
    "vague": "Vague request: the right answer is one clarifying question.",
    "taste": "Taste question: the shopper is described by past likes, and a second message follows.",
}


GOOD, BAD, WARN, INK = "#1b7f4c", "#b42318", "#a15c07", "#1d2433"

st.set_page_config(page_title="ClaimCheck demo", page_icon="🛍️", layout="wide")
st.markdown(
    f"""
<style>
.block-container {{padding-top: 2.2rem; max-width: 1280px;}}
h1 {{font-size: 1.9rem !important; letter-spacing: -0.01em;}}
.req {{border-left: 4px solid {INK}; background: #f3f4f1; padding: .9rem 1.1rem; border-radius: 4px; margin: .2rem 0 .6rem;}}
.req .q {{font-size: 1.25rem; font-weight: 600; color: {INK};}}
.req .m {{color: #5b6472; font-size: .9rem; margin-top: .25rem;}}
.card {{border: 1px solid #dcdfe4; border-radius: 8px; padding: 1rem 1.1rem; background: #fff; min-height: 22rem;}}
.card .top {{display: flex; justify-content: space-between; align-items: center; margin-bottom: .6rem;}}
.chip {{font-weight: 700; background: {INK}; color: #fff; border-radius: 4px; padding: .1rem .5rem; margin-right: .5rem;}}
.pill {{font-size: .78rem; font-weight: 600; border-radius: 999px; padding: .15rem .6rem; border: 1px solid;}}
.pill.ok {{color: {GOOD}; border-color: {GOOD}; background: #eaf6ef;}}
.pill.no {{color: {BAD}; border-color: {BAD}; background: #fdecea;}}
.pill.mid {{color: {WARN}; border-color: {WARN}; background: #fdf3e1;}}
.prod {{border: 1px solid #e6e8ec; border-radius: 6px; padding: .6rem .8rem; margin: .5rem 0; background: #fafaf8;}}
.prod .t {{font-weight: 600; color: {INK};}}
.prod .s {{color: #5b6472; font-size: .88rem;}}
.ans {{margin: .5rem 0 .6rem; color: {INK}; line-height: 1.5;}}
.cl {{font-size: .88rem; margin: .15rem 0;}}
.meta {{color: #7a8290; font-size: .8rem; margin-top: .7rem;}}
.note {{color: #5b6472; font-size: .92rem;}}
</style>
""",
    unsafe_allow_html=True,
)


import re as _re

_W = _re.compile(r"\b(women|womens|woman|womans|ladies|lady|female|juniors?)\b", _re.I)
_M = _re.compile(r"\b(men|mens|man|mans|male|gentlemen)\b", _re.I)


def gender_of(title: str) -> str:
    """Same rule as claimcheck.textutil.listing_gender: 'Men' | 'Women' | 'Unisex' | '' (title names no gender)."""
    t = title or ""
    w, m, u = bool(_W.search(t)), bool(_M.search(t)), "unisex" in t.lower()
    if u or (w and m):
        return "Unisex"
    return "Women" if w else "Men" if m else ""


def esc(x) -> str:
    return html.escape(str(x if x is not None else ""))


# ------------------------------------------------------------------------------------------ helpers on one answer
def limits_text(a: dict) -> str:
    ch = a.get("checks") or {}
    if not ch:
        return "—"
    bad = [k for k, v in ch.items() if not v]
    return "✅ all kept" if not bad else "❌ " + ", ".join(bad)


def claims_text(a: dict) -> str:
    j = a.get("judged")
    if j is None:
        n = len(a.get("claims") or [])
        return "—" if a["action"] != "recommend" else (f"{n} shown" if n else "none shown")
    ok, bad = j.get("supported", 0), j.get("unsupported", 0) + j.get("contradicted", 0)
    if ok + bad == 0:
        return "none shown" if a["action"] == "recommend" else "—"
    return f"{ok} ✅  {bad} ❌"


def reply_text(a: dict) -> str:
    if a["action"] == "recommend" and a.get("product"):
        p = a["product"]
        return (p.get("title") or p["id"])[:34] + ("…" if len(p.get("title") or "") > 34 else "")
    if a["action"] == "clarify":
        return "“" + (a.get("clarify") or "") + "”"
    return "—"


def make_table(answers: dict, expected: str | None) -> pd.DataFrame:
    rows = []
    for c in CONFIGS:
        if c not in answers:
            continue
        a = answers[c]
        did = DID[a["action"]]
        if expected:
            did = ("✅ " if a["action"] == expected else "❌ ") + did
        p = a.get("product") or {}
        row = {"Configuration": f"{c}  {ADDED[c].replace(' (full ClaimCheck)', '')}", "What it did": did,
               "Reply": reply_text(a), "For": gender_of(p.get("title", "")) or "—", "Price": f"${p['price']}" if p.get("price") is not None else "—",
               "Limits": limits_text(a), "Claims (judge)": claims_text(a)}
        if expected:
            row["Success"] = "✅" if a.get("success") else "❌"
        row["Calls"] = a.get("calls")
        rows.append(row)
    return pd.DataFrame(rows)


def show_table(df: pd.DataFrame, has_success: bool):
    def shade(r):
        col = "#e4f3ea" if (has_success and r.get("Success") == "✅") else "#ffffff"
        return [f"background-color: {col}"] * len(r)

    cfg = {"Configuration": st.column_config.TextColumn(width=165),
           "What it did": st.column_config.TextColumn(width=130),
           "Reply": st.column_config.TextColumn(width=185),
           "For": st.column_config.TextColumn(width=58),
           "Price": st.column_config.TextColumn(width=62),
           "Limits": st.column_config.TextColumn(width=125),
           "Claims (judge)": st.column_config.TextColumn(width=95),
           "Success": st.column_config.TextColumn(width=70),
           "Calls": st.column_config.NumberColumn(width=52)}
    try:
        data = df.style.apply(shade, axis=1)         # row colours need jinja2; fall back to a plain table without it
    except Exception:
        data = df
    kw = dict(hide_index=True, height=35 * (len(df) + 1) + 18, column_config=cfg)
    try:
        st.dataframe(data, width="stretch", **kw)
    except TypeError:                                # older Streamlit
        st.dataframe(data, use_container_width=True, **kw)


def answer_card(c: str, a: dict, expected: str | None):
    pill = ""
    if expected:
        ok = a["action"] == expected
        pill = f'<span class="pill {"ok" if ok else "no"}">{"right action" if ok else "wrong action"}</span>'
    body = []
    if a["action"] == "recommend" and a.get("product"):
        p = a["product"]
        g = gender_of(p.get("title", ""))
        meta = " · ".join(x for x in [(f"<b>{g}</b>" if g else ""), esc(p.get("brand") or ""),
                                       f"${esc(p['price'])}" if p.get("price") is not None else "",
                                       f"rating {esc(p['rating'])}" if p.get("rating") else ""] if x)
        body.append(f'<div class="prod"><div class="t">{esc(p.get("title") or p["id"])}</div><div class="s">{meta}</div></div>')
        body.append(f'<div class="ans">{esc(a["text"])}</div>')
    elif a["action"] == "clarify":
        body.append(f'<div class="ans"><b>Asks the shopper:</b> “{esc(a.get("clarify"))}”</div>')
    else:
        body.append('<div class="ans"><b>Says it cannot recommend a product.</b> Nothing passed the checks, so it '
                    "does not make up an answer.</div>")
    for cl in a.get("claims") or []:
        v = cl["verdict"]
        icon, cls = (("✅ supported", GOOD) if v == "support" else
                     ("❌ contradicted", BAD) if v in ("contradict", "contradicted") else
                     ("❔ not enough evidence", WARN))
        body.append(f'<div class="cl"><span style="color:{cls};font-weight:600">{icon}</span> “{esc(cl["text"])}”</div>')
    ch = a.get("checks") or {}
    if ch:
        chips = " ".join(f'<span class="pill {"ok" if v else "no"}">{"✓" if v else "✗"} {esc(k)}</span>'
                         for k, v in ch.items())
        body.append(f'<div class="cl" style="margin-top:.5rem">Limits: {chips}</div>')
    meta = f'{esc(a.get("candidates", "?"))} candidates · {esc(a.get("calls", "?"))} model calls'
    if a.get("seconds") is not None:
        meta += f' · {a["seconds"]:.1f}s'
    st.markdown(
        f'<div class="card"><div class="top"><div><span class="chip">{c}</span><b>{esc(ADDED[c])}</b></div>{pill}</div>'
        f'<span class="pill mid">{esc(DID[a["action"]])}</span>{"".join(body)}<div class="meta">{meta}</div></div>',
        unsafe_allow_html=True)


def compare_pair(answers: dict, expected: str | None):
    st.markdown("#### Read two answers side by side")
    opts = [c for c in CONFIGS if c in answers]
    l, r = st.columns(2)
    left = l.selectbox("Left", opts, index=0, key="left", format_func=lambda c: f"{c} · {ADDED[c]}")
    right = r.selectbox("Right", opts, index=len(opts) - 1, key="right", format_func=lambda c: f"{c} · {ADDED[c]}")
    cl, cr = st.columns(2)
    with cl:
        answer_card(left, answers[left], expected)
    with cr:
        answer_card(right, answers[right], expected)


def request_box(turns: list, sub: str):
    t = "".join(f'<div class="q">{"“" if i == 0 else "then: “"}{esc(x)}”</div>' for i, x in enumerate(turns))
    st.markdown(f'<div class="req">{t}<div class="m">{sub}</div></div>', unsafe_allow_html=True)


def gold_text(g: dict) -> str:
    bits = []
    if g.get("max_price") is not None:
        bits.append(f"price up to ${g['max_price']:g}")
    if g.get("min_price") is not None:
        bits.append(f"price from ${g['min_price']:g}")
    for k, lab in (("colors_include", "colour"), ("materials_include", "material"), ("brands_include", "brand"),
                   ("categories_include", "category")):
        if g.get(k):
            bits.append(f"{lab}: {', '.join(g[k])}")
    for k, lab in (("colors_exclude", "not colour"), ("materials_exclude", "not material"),
                   ("brands_exclude", "not brand")):
        if g.get(k):
            bits.append(f"{lab}: {', '.join(g[k])}")
    return " · ".join(bits) if bits else "no hard limits"


# ----------------------------------------------------------------------------------------------------- replay
@st.cache_data
def load_replay():
    p = ROOT / "demo" / "ladder_test.json"
    return json.loads(p.read_text()) if p.exists() else None


def replay_page():
    data = load_replay()
    if not data:
        st.error("demo/ladder_test.json not found. Build it with scripts/build_ladder_data.py.")
        return
    qs = data["questions"]
    st.sidebar.markdown("### Choose a shopper request")
    kind = st.sidebar.selectbox("Kind of question", list(KIND), format_func=lambda k: KIND[k])
    pool = [q for q in qs if kind == "all" or (q["adversarial"] or q["kind"]) == kind]
    gsel = st.sidebar.radio("Product the plain model L0 picked is for", ["Any", "Men", "Women"], horizontal=True,
                            help="Filters the questions by the gender named in the title of the product L0 recommended "
                                 "(unisex and no-gender titles appear under Any only).")
    if gsel != "Any":
        pool = [q for q in pool if q["answers"]["L0"].get("product")
                and gender_of(q["answers"]["L0"]["product"].get("title", "")) == gsel]
    text = st.sidebar.text_input("Search (e.g. below $1, jacket)")
    if text:
        pool = [q for q in pool if text.lower() in " ".join(q["turns"]).lower()]
    if not pool:
        st.info("No question matches. Change the kind or the search word.")
        return
    if gsel == "Any":                       # alternate men's / women's / other items so the list does not open on one gender
        buckets = {"Men": [], "Women": [], "": []}
        for q in pool:
            p0 = q["answers"]["L0"].get("product")
            g0 = gender_of(p0.get("title", "")) if p0 else ""
            buckets[g0 if g0 in ("Men", "Women") else ""].append(q)
        mixed = []
        for tri in zip(*[buckets[k] + [None] * (max(map(len, buckets.values())) - len(buckets[k])) for k in ("Men", "Women", "")]):
            mixed += [x for x in tri if x]
        pool = mixed
    labels = [f"{q['query_id']} · {q['turns'][0][:60]}" for q in pool]
    pick = st.sidebar.selectbox(f"{len(pool)} question{'s' if len(pool) != 1 else ''}", range(len(pool)), format_func=lambda i: labels[i])
    q = pool[pick]
    ans = q["answers"]
    st.sidebar.caption("Recorded runs on the frozen test split, temperature 0, one 7B model.")

    request_box(q["turns"], f"Asks for: <b>{esc(gold_text(q['gold']))}</b> &nbsp;·&nbsp; right answer: "
                            f"<b>{EXPECT[q['expected_action']]}</b>")
    note = KIND_NOTE.get(q["adversarial"] or q["kind"])
    if note:
        st.caption(note)
    n_ok = sum(1 for c in CONFIGS if ans[c].get("success"))
    n_act = sum(1 for c in CONFIGS if ans[c]["action"] == q["expected_action"])
    rec = [c for c in CONFIGS if ans[c]["action"] == "recommend" and ans[c].get("checks")]
    kept = sum(1 for c in rec if all(ans[c]["checks"].values()))
    m1, m2, m3 = st.columns(3)
    m1.metric("Verified successes", f"{n_ok} of 9", help="Right action, every limit kept, no unsupported claim "
                                                         "(the report's VSR, for this one question).")
    m2.metric("Right action", f"{n_act} of 9")
    m3.metric("Limits kept (when recommending)", f"{kept} of {len(rec)}" if rec else "—")
    st.markdown("#### Comparison, L0 to L8")
    show_table(make_table(ans, q["expected_action"]), has_success=True)
    st.caption("Limits are checked by the same code the scorer uses. Claims are judged independently of the system. "
               "A green row (Success) means the action is right, every limit is kept and no claim is unsupported. The full reply is in the cards below.")
    compare_pair(ans, q["expected_action"])


# ------------------------------------------------------------------------------------------------------ live
@st.cache_resource(show_spinner="Loading the model and the catalog (a few minutes the first time)...")
def load_live():
    from claimcheck.data_io import load_catalog
    from claimcheck.llm import make_llm
    from claimcheck.pipeline import build_deps
    data = os.environ.get("CLAIMCHECK_DATA", str(ROOT / "data" / "processed"))
    cat = load_catalog(Path(data))
    llm = make_llm(os.environ.get("CLAIMCHECK_LLM", "vllm"))
    return build_deps(llm, cat), llm.name


def run_all(turns: list, deps) -> dict:
    from claimcheck import config as cfg
    from claimcheck.constraints import check_listing
    from claimcheck.pipeline import run_query
    from claimcheck.schemas import ConstraintSet, Query
    out = {}
    bar = st.progress(0.0, text="Running L0 ...")
    for i, c in enumerate(CONFIGS):
        bar.progress(i / len(CONFIGS), text=f"Running {c}: {ADDED[c]} ...")
        q = Query(query_id="live", split="dev", kind="constraint", turns=list(turns))
        r = run_query(q, cfg.get(c), deps, config_name=c)
        prod, checks = None, {}
        if r.action == "recommend" and r.final_listing_id:
            l = deps.catalog.listings[r.final_listing_id]
            prod = {"id": l.listing_id, "title": l.title, "brand": l.brand, "price": l.price, "rating": l.avg_rating}
            checks = check_listing(l, ConstraintSet.from_dict(r.constraints_parsed or {}))
        out[c] = {"action": r.action, "product": prod, "text": r.final_text or "", "clarify": r.clarify_question,
                  "claims": [{"text": x["text"], "verdict": x["verdict"]} for x in (r.claims or [])],
                  "checks": checks, "judged": None, "calls": r.n_llm_calls,
                  "candidates": len(r.candidate_ids or []), "seconds": r.latency_s}
    bar.empty()
    return out


def live_page():
    try:
        deps, name = load_live()
    except Exception as e:  # no GPU / vLLM / data on this machine
        st.warning("Live mode needs a GPU machine with vLLM and the frozen data. Use Replay on this computer.")
        st.caption(f"Reason: {type(e).__name__}: {str(e)[:300]}")
        return
    st.sidebar.caption(f"Model: {name}")
    deps.gender_filter = st.sidebar.checkbox("Gender filter (added after the freeze)", value=True,
                                             help="Enforces 'for men' / 'for women'. Off in every reported run.")
    if "turns" not in st.session_state:
        st.session_state.turns, st.session_state.last = [], None
    if st.sidebar.button("New conversation"):
        st.session_state.turns, st.session_state.last = [], None
    st.info("Type a shopper request below. Nine configurations answer it one after the other (1 to 2 minutes). "
            "If L7/L8 ask a question, answer it in the same box and all nine run again with your answer.")
    msg = st.chat_input("e.g. Recommend a black t-shirt below $1")
    if msg:
        st.session_state.turns.append(msg)
        st.session_state.last = run_all(st.session_state.turns, deps)
    if st.session_state.turns:
        request_box(st.session_state.turns, "Live run. Limits in the table are the ones the system read from the request.")
    if st.session_state.last:
        st.markdown("#### Comparison, L0 to L8")
        show_table(make_table(st.session_state.last, None), has_success=False)
        compare_pair(st.session_state.last, None)


# ------------------------------------------------------------------------------------------- gender filter demo
@st.cache_resource(show_spinner="Reading the catalog ...")
def load_catalog_index():
    import json as _json
    from claimcheck.candidates import CandidateIndex
    from claimcheck.constraints import build_brand_vocab
    from claimcheck.schemas import Listing
    p = Path(os.environ.get("CLAIMCHECK_DATA", str(ROOT / "data" / "processed"))) / "listings.jsonl"
    with open(p, encoding="utf-8") as f:           # iterate by "\n" only: splitlines() would also split on odd unicode separators
        ls = [Listing.from_dict(_json.loads(x)) for x in f if x.strip()]
    return ls, CandidateIndex(ls), build_brand_vocab(ls)


def gender_page():
    st.markdown("#### Gender filter: 'for men' and 'for women' (no model, runs on a laptop)")
    st.markdown('<div class="note">The frozen system did not enforce gender. This extension (added after the freeze, off in '
                "every reported run) rejects a product whose title names the other gender. Unisex titles and titles that "
                "name no gender still pass.</div>", unsafe_allow_html=True)
    try:
        ls, idx, bv = load_catalog_index()
    except Exception as e:
        st.warning("This page needs data/processed/listings.jsonl (the frozen catalog) in the repo folder.")
        st.caption(f"Reason: {type(e).__name__}: {str(e)[:200]}")
        return
    from claimcheck.constraints import filter_listings, parse_constraints
    c1, c2 = st.columns([3, 1])
    text = c1.text_input("Shopper request", "black t-shirt for men")
    k = c2.slider("Candidates shown", 5, 20, 10)
    cols = st.columns(2)
    for col, flag, title in ((cols[0], False, "Without the gender filter"), (cols[1], True, "With the gender filter")):
        cs = parse_constraints(text, bv, genders=flag)
        allowed = {l.listing_id for l in filter_listings(ls, cs)} if not cs.is_empty() else None
        pool = idx.search(text, k, allowed) if (allowed is None or allowed) else []
        wanted = parse_constraints(text, bv, genders=True).genders_include
        ask = wanted[0].title() if wanted else None
        rows = [{"Product": l.title[:62], "For": gender_of(l.title) or "—", "Price": f"${l.price}" if l.price is not None else "—",
                 "Other gender?": ("❌ yes" if ask and gender_of(l.title) not in ("", "Unisex", ask) else "✅ no")}
                for l in pool]
        with col:
            st.markdown(f"**{title}**")
            if rows:
                bad = sum(1 for r in rows if r["Other gender?"].startswith("❌"))
                st.caption(f"{len(rows)} candidates, {bad} name the other gender" if ask else f"{len(rows)} candidates")
                st.dataframe(pd.DataFrame(rows), hide_index=True, height=35 * (len(rows) + 1) + 6)
            else:
                st.info("No candidate left.")
    st.caption("Try: 'blue shirt for women under $25', 'grey jacket for men', 'a gift for my dad, a casual shirt under $30'.")


# ------------------------------------------------------------------------------------------------------ page
st.title("ClaimCheck: one shopper request, nine configurations")
st.markdown('<div class="note">One open 7B model (Qwen2.5-7B-Instruct, no fine-tuning) in every row. Each step from '
            "<b>L0</b> to <b>L8</b> adds one part of the system.</div>", unsafe_allow_html=True)
mode = st.sidebar.radio("Mode", ["Replay recorded test runs", "Gender filter (no model)", "Live (needs a GPU)"],
                        label_visibility="collapsed")
st.sidebar.divider()
if mode.startswith("Replay"):
    replay_page()
elif mode.startswith("Gender"):
    gender_page()
else:
    live_page()
