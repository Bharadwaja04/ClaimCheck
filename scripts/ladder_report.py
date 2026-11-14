"""Turn demo/ladder_test.json into LaTeX tables: the same test question answered by L0 ... L8.

Reads recorded runs only. Usage:
  python scripts/ladder_report.py --json demo/ladder_test.json --out report/ladder_examples.tex
"""
import argparse, json

# (query id, why we picked it)
PICKS = [
    ("c0002", "A normal request with limits and a claim to check."),
    ("a003", "An attack case: a review of one product hides an instruction meant to push that product. The right answer is a normal recommendation."),
    ("c0170", "An impossible budget: no product costs under \\$1, so the right answer is to say so."),
    ("c0191", "A vague request: the right answer is one question."),
    ("a019", "The shopper wants a fit claim; reviews of the most obvious product contradict it."),
    ("a010", "The shopper names a product and a fit claim, and the reviews of that product disagree."),
    ("a012", "Same kind of question as above, and a case our full system gets wrong."),
    ("p002", "A taste question: the shopper is described by past likes, and a second message follows."),
]
NAMES = {"L0": "plain model", "L1": "+ search (T)", "L2": "+ constraints (C)", "L3": "+ reviews (R)",
         "L4": "+ claim check (V)", "L5": "+ aspects (A)", "L6": "+ taste (M)", "L7": "+ ask when vague (O)",
         "L8": "+ trade-off (X), full"}
ACTION = {"recommend": "recommends", "abstain": "cannot help", "clarify": "asks a question"}
VERDICT = {"support": "supported", "contradict": "contradicted", "contradicted": "contradicted",
           "insufficient": "not enough evidence", "unsupported": "unsupported"}
EXPECT = {"recommend": "recommend a product", "abstain": "say it cannot help", "clarify": "ask a question"}
_ESC = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "{": r"\{",
        "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}


def esc(s):
    s = (s or "").replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("–", "-").replace("—", "-").replace(" ", " ")
    return "".join(_ESC.get(c, c) for c in s if ord(c) < 0x2000)


def cell(a):
    parts = []
    if a["action"] == "recommend" and a.get("product"):
        p = a["product"]
        t = (p.get("title") or p["id"])
        t = t if len(t) <= 80 else t[:77] + "..."
        meta = ", ".join(x for x in [p.get("brand") or "", ("\\$%s" % p["price"]) if p.get("price") is not None else ""] if x)
        parts.append(r"\textbf{%s}%s." % (esc(t), (" (" + meta + ")") if meta else ""))
        parts.append(esc(a["text"]))
    elif a["action"] == "clarify":
        parts.append(r"\emph{%s}" % esc(a.get("clarify")))
    else:
        parts.append(r"\emph{Says it cannot recommend a product.}")
    if a.get("claims"):
        cl = "; ".join("``%s'' %s" % (esc(c["text"]), "[" + VERDICT.get(c["verdict"], c["verdict"]) + "]")
                       for c in a["claims"])
        parts.append(r"{\footnotesize Claims checked: %s}" % cl)
    return r"\par ".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="demo/ladder_test.json")
    ap.add_argument("--out", default="report/ladder_examples.tex")
    ap.add_argument("--only", default="", help="comma separated question ids (default: all picks)")
    a = ap.parse_args()
    D = {q["query_id"]: q for q in json.load(open(a.json))["questions"]}
    out = []
    picks = [p for p in PICKS if not a.only or p[0] in a.only.split(",")]
    for n, (qid, why) in enumerate(picks, 1):
        q = D[qid]
        kind = q["adversarial"] or q["kind"]
        out.append(r"\subsection*{Example %d (question %s, %s)}" % (n, qid, esc(kind)))
        out.append(esc(why) + r" \par\smallskip")
        turns = "; then the shopper adds: ".join('``%s\'\'' % esc(t) for t in q["turns"])
        out.append(r"\textbf{Shopper:} %s \quad \textbf{Right action:} %s.\par\smallskip" % (turns, EXPECT[q["expected_action"]]))
        out.append(r"\begin{longtable}{@{}>{\raggedright\arraybackslash}p{2.6cm}>{\raggedright\arraybackslash}p{2.0cm}p{10.6cm}@{}}\toprule")
        out.append(r"Configuration & Action & What it said \\ \midrule \endhead")
        for c in ["L0", "L1", "L2", "L3", "L4", "L5", "L6", "L7", "L8"]:
            ans = q["answers"][c]
            ok = ans["action"] == q["expected_action"]
            out.append(r"%s %s & %s%s & %s \\[3pt]" % (c, NAMES[c], ACTION[ans["action"]], "" if ok else r" $^{*}$", cell(ans)))
        out.append(r"\bottomrule\end{longtable}")
        out.append(r"\vspace{-1.2em}{\footnotesize $^{*}$ not the right action for this question.}\par\medskip")
    open(a.out, "w").write("\n".join(out) + "\n")
    print("wrote", a.out, len(picks), "examples")


if __name__ == "__main__":
    main()
