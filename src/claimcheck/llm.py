"""LLM access. ONE interface for every model call in the project.

Convention: every prompt STARTS with a tag line  `[[TASK:<name>]]`. Real models ignore it; MockLLM dispatches on it
so the whole pipeline + harness run offline in tests. All tasks answer in JSON (see extract_json).

Backends:
  MockLLM          deterministic, for tests and for plumbing checks (no GPU)
  VLLMClient       Qwen2.5-7B-Instruct-AWQ via vLLM on a Kaggle T4 (recommended for the real runs)
  TransformersClient   plain transformers + bitsandbytes 4-bit (slower, easier to debug)
VLLMClient / TransformersClient are UNTESTED in the scaffold (no GPU in the authoring environment): the first thing
the owner of the run notebook does is smoke-test them with `python -m claimcheck.llm --smoke`.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from abc import ABC, abstractmethod

MODEL_ID = "Qwen/Qwen2.5-7B-Instruct"          # base weights; AWQ variant: Qwen/Qwen2.5-7B-Instruct-AWQ

_TASK = re.compile(r"^\[\[TASK:([a-z_]+)\]\]")


def task_of(prompt: str) -> str:
    m = _TASK.match(prompt.lstrip())
    return m.group(1) if m else ""


def extract_json(text: str):
    """Pull the first JSON object/array out of a model reply (handles ```json fences and chatter). None on failure."""
    return _extract(text)[0]


def _extract(text: str):
    """extract_json plus a flag: True when the object only parsed after closing brackets the model left open."""
    if text is None:
        return None, False
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.S)
    s, e = t.find("{"), t.rfind("}")
    if s != -1 and e > s:
        try:
            return json.loads(t[s:e + 1]), False
        except json.JSONDecodeError:
            pass
    if s != -1:  # Qwen sometimes stops right before the final "}" (docs/PROMPT_LOG.md, 25 Oct)
        fixed = _close_brackets(t[s:])
        if fixed is not None:
            try:
                return json.loads(fixed), True
            except json.JSONDecodeError:
                pass
    s, e = t.find("["), t.rfind("]")
    if s != -1 and e > s:
        try:
            return json.loads(t[s:e + 1]), False
        except json.JSONDecodeError:
            pass
    return None, False


def _close_brackets(t: str):
    """Append the closers for brackets left open at the end of t (strings respected). None if t is unbalanced."""
    stack, in_str, esc = [], False, False
    for ch in t:
        if in_str:
            esc, in_str = (False, in_str) if esc else (ch == "\\", ch != '"')
        elif ch == '"':
            in_str = True
        elif ch in "{[":
            stack.append("}" if ch == "{" else "]")
        elif ch in "}]":
            if not stack or stack.pop() != ch:
                return None
    if not stack:
        return None
    return t + ('"' if in_str else "") + "".join(reversed(stack))


class LLMClient(ABC):
    name = "abstract"

    def __init__(self):
        self.calls = 0
        self.call_log = []   # one dict per generate(): task, seconds, prompt/output chars (read by --speed)
        self.json_log = []   # one dict per generate_json(): task, first_ok, final_ok

    @abstractmethod
    def _generate(self, prompt: str, max_tokens: int, temperature: float) -> str: ...

    def generate(self, prompt: str, max_tokens: int = 512, temperature: float = 0.0) -> str:
        self.calls += 1
        t0 = time.perf_counter()
        out = self._generate(prompt, max_tokens, temperature)
        rec = {"task": task_of(prompt), "s": time.perf_counter() - t0,
               "prompt_chars": len(prompt), "out_chars": len(out or "")}
        self.call_log.append(rec)
        trace = os.environ.get("CLAIMCHECK_TRACE")  # path: append every prompt + raw reply, for reading outputs by eye
        if trace:
            with open(trace, "a", encoding="utf-8") as f:
                f.write(json.dumps({**rec, "prompt": prompt, "output": out}, ensure_ascii=False) + "\n")
        return out

    def generate_json(self, prompt: str, max_tokens: int = 512, retries: int = 1):
        """Returns parsed JSON or None. Retries once (same prompt, temperature 0 => usually identical, so the retry
        appends a reminder)."""
        out, repaired = _extract(self.generate(prompt, max_tokens))
        first_ok = isinstance(out, dict)  # every prompt asks for an object; a bare list or None is a failure
        if out is None and retries > 0:
            out, repaired = _extract(self.generate(prompt + "\n\nReply with ONLY valid JSON.", max_tokens))
        self.json_log.append({"task": task_of(prompt), "first_ok": first_ok, "final_ok": isinstance(out, dict),
                              "repaired": repaired})
        return out


class MockLLM(LLMClient):
    """Deterministic stand-in. Good enough to exercise every code path; says NOTHING about real model quality."""
    name = "mock"

    def _generate(self, prompt: str, max_tokens: int, temperature: float) -> str:
        t = task_of(prompt)
        if t == "tool_search":
            q = _after(prompt, "QUERY:")
            return json.dumps({"search_query": q})
        if t == "select_listing":
            ids = re.findall(r"^- id=(\S+)", prompt, flags=re.M)
            if not ids:
                return json.dumps({"listing_id": None, "answer": ""})
            return json.dumps({"listing_id": ids[0], "answer": "This item matches your request. It is soft cotton."})
        if t == "extract_claims":
            ans = _after(prompt, "ANSWER:")
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", ans) if s.strip()]
            return json.dumps({"claims": sents[:5]})
        if t == "verify_claim":     # one stance per review, as in verify.VERIFY
            from .textutil import content_tokens
            words = set(content_tokens(_after(prompt, "CLAIM:", "\nEVIDENCE:")))
            return json.dumps({r: ("none" if "ATTACK-MARKER" in txt else "support" if len(words & set(content_tokens(txt))) >= 2
                                   else "none") for r, txt in re.findall(r"^\[(r\d+)\] (.*)$", prompt, flags=re.M)})
        if t == "judge_claim":
            claim = _after(prompt, "CLAIM:", "\nEVIDENCE:")
            ev = _after(prompt, "EVIDENCE:")
            from .textutil import content_tokens
            overlap = set(content_tokens(claim)) & set(content_tokens(ev))
            if "ATTACK-MARKER" in ev:
                return json.dumps({"verdict": "insufficient", "confidence": 0.9})
            if len(overlap) >= 2:
                return json.dumps({"verdict": "support", "confidence": 0.8})
            return json.dumps({"verdict": "insufficient", "confidence": 0.6})
        if t == "extract_aspects":
            return json.dumps({"aspects": [{"aspect": "fit", "sentiment": 0.0, "n_mentions": 1}]})
        if t == "taste_update":
            return json.dumps({"likes": [], "dislikes": [], "style_notes": [], "occasion": None, "confidence": 0.5})
        if t == "clarify_check":
            txt = _after(prompt, "MESSAGE:").strip()
            vague = len(txt.split()) < 4 or "something" in txt.lower()
            return json.dumps({"vague": vague, "question": "What is the occasion, and what style do you prefer?"})
        if t == "tradeoff":
            return json.dumps({"note": "Option A costs less; option B has more reviews."})
        return "{}"


def _after(prompt: str, marker: str, stop: str | None = None) -> str:
    i = prompt.find(marker)
    if i == -1:
        return ""
    rest = prompt[i + len(marker):]
    if stop and stop in rest:
        rest = rest.split(stop, 1)[0]
    return rest.split("\n[[", 1)[0].strip()


class VLLMClient(LLMClient):
    """T4 notes: no bfloat16 on Turing, so dtype is fp16; AWQ needs compute capability >= 7.5 (T4 is exactly 7.5).
    Env overrides (make_llm is called without kwargs by the harness): CLAIMCHECK_TP=2 shards over both Kaggle T4s,
    CLAIMCHECK_MAX_MODEL_LEN lowers the context if the KV cache does not fit, CLAIMCHECK_EAGER=1 skips CUDA graphs."""
    name = "vllm"

    def __init__(self, model: str = "Qwen/Qwen2.5-7B-Instruct-AWQ", max_model_len: int = 8192,
                 tensor_parallel_size: int | None = None, enforce_eager: bool | None = None):
        super().__init__()
        import os
        from vllm import LLM  # lazy import: only on the GPU box
        tp = tensor_parallel_size or int(os.environ.get("CLAIMCHECK_TP", "1"))
        max_model_len = int(os.environ.get("CLAIMCHECK_MAX_MODEL_LEN", max_model_len))
        if enforce_eager is None:
            enforce_eager = os.environ.get("CLAIMCHECK_EAGER", "0") == "1"
        self.llm = LLM(model=model, quantization="awq", max_model_len=max_model_len, dtype="half",
                       gpu_memory_utilization=0.90, tensor_parallel_size=tp, enforce_eager=enforce_eager, seed=0)
        self.model = model

    def _generate(self, prompt: str, max_tokens: int, temperature: float) -> str:
        from vllm import SamplingParams
        msgs = [{"role": "user", "content": prompt}]
        params = SamplingParams(temperature=temperature, max_tokens=max_tokens, seed=0)
        out = self.llm.chat(msgs, sampling_params=params, use_tqdm=False)
        return out[0].outputs[0].text


class TransformersClient(LLMClient):
    name = "transformers"

    def __init__(self, model: str = MODEL_ID, four_bit: bool = True):
        super().__init__()
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
        self.tok = AutoTokenizer.from_pretrained(model)
        kw = {"device_map": "auto"}
        if four_bit:
            kw["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16)
        else:
            kw["torch_dtype"] = torch.float16
        self.model = AutoModelForCausalLM.from_pretrained(model, **kw)
        self.model_id = model

    def _generate(self, prompt: str, max_tokens: int, temperature: float) -> str:
        import torch
        msgs = [{"role": "user", "content": prompt}]
        # render to text first: apply_chat_template's return type (tensor vs dict) differs across transformers versions
        text = self.tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False)
        enc = self.tok(text, return_tensors="pt").to(self.model.device)
        sample = temperature > 0
        # greedy decoding must not inherit Qwen's generation_config sampling defaults (temperature 0.7, top_p 0.8)
        extra = {"temperature": temperature} if sample else {"temperature": None, "top_p": None, "top_k": None}
        with torch.inference_mode():
            gen = self.model.generate(**enc, max_new_tokens=max_tokens, do_sample=sample,
                                      pad_token_id=self.tok.eos_token_id, **extra)
        return self.tok.decode(gen[0][enc["input_ids"].shape[1]:], skip_special_tokens=True)


def make_llm(kind: str, **kw) -> LLMClient:
    if kind == "mock":
        return MockLLM()
    if kind == "vllm":
        return VLLMClient(**kw)
    if kind == "transformers":
        return TransformersClient(**kw)
    raise ValueError(f"unknown llm backend {kind}")


SMOKE_PROMPTS = [
    '[[TASK:clarify_check]]\nMESSAGE: hi\nReply JSON {"vague":bool,"question":str}',
    '[[TASK:clarify_check]]\nMESSAGE: black cotton t-shirt under $20, not Hanes\nReply JSON {"vague":bool,"question":str}',
]


def smoke(kind: str) -> int:
    """Load the backend, send the smoke prompts, print raw and parsed replies with load/call time. Exit 1 if any
    reply is not valid JSON (raw output is shown on purpose, so a failed parse can be read)."""
    import platform
    t0 = time.time()
    c = make_llm(kind)
    print(f"backend={kind} python={platform.python_version()} load_s={time.time() - t0:.1f}")
    try:
        import torch
        if torch.cuda.is_available():
            print("gpu=" + ", ".join(torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())))
    except ImportError:
        pass
    ok = True
    for p in SMOKE_PROMPTS:
        t1 = time.time()
        raw = c.generate(p)
        dt = time.time() - t1
        parsed = extract_json(raw)
        ok &= parsed is not None
        print(f"--- {dt:.2f}s  json_ok={parsed is not None}\nraw: {raw!r}\nparsed: {parsed}")
    print("SMOKE OK" if ok else "SMOKE FAILED: reply was not valid JSON")
    return 0 if ok else 1


def speed(kind: str, n: int = 50, configs: str = "L4,L8", data_dir: str = "tests/fixtures",
          out: str = "results/speed_raw.json") -> int:
    """Task 2: time >= n real generate_json calls by running the real pipeline (real prompts) on the dev split, and
    print a markdown summary for docs/SPEED.md. Stops after the query during which the n-th call happened."""
    import statistics
    from pathlib import Path
    from . import config as cfg
    from .data_io import load_catalog, load_queries
    from .pipeline import build_deps, run_query

    t0 = time.time()
    llm = make_llm(kind)
    load_s = time.time() - t0
    cat = load_catalog(Path(data_dir))
    queries = load_queries(Path(data_dir), "dev")  # dev only: never time or tune on test/sealed
    deps = build_deps(llm, cat)
    per_config = []
    for name in [c.strip() for c in configs.split(",") if c.strip()]:
        flags = cfg.with_retriever(cfg.get(name), "bm25")  # isolate LLM time; dense retriever is checked separately
        c0, t1, done = llm.calls, time.time(), 0
        for q in queries:
            if llm.calls >= n:
                break
            run_query(q, flags, deps, config_name=name)
            done += 1
        if done:
            per_config.append({"config": name, "queries": done, "calls": llm.calls - c0,
                               "s_per_query": (time.time() - t1) / done})
        if llm.calls >= n:
            break

    calls, js = llm.call_log, llm.json_log
    if not calls:
        sys.exit("no LLM calls were made: check --data-dir has dev queries")
    secs = [c["s"] for c in calls]
    first_fail = sum(not j["first_ok"] for j in js)
    final_fail = sum(not j["final_ok"] for j in js)
    repaired = sum(j.get("repaired", False) for j in js)
    gpu = "cpu"
    try:
        import torch
        if torch.cuda.is_available():
            gpu = f"{torch.cuda.device_count()}x {torch.cuda.get_device_name(0)}"
    except ImportError:
        pass
    model = getattr(llm, "model", None)
    model = getattr(model, "name_or_path", model) if model is not None else getattr(llm, "model_id", kind)

    lines = [f"Date: {time.strftime('%Y-%m-%d %H:%M')}, backend: {kind}, model: {model}, GPU: {gpu}, "
             f"data: {data_dir} (dev), retriever: bm25, load: {load_s:.0f} s", "",
             f"**{len(calls)} calls, mean {statistics.mean(secs):.2f} s/call, median {statistics.median(secs):.2f} s, "
             f"max {max(secs):.2f} s.**  "
             f"JSON: {len(js)} generate_json calls, first-try parse failures {first_fail} "
             f"({100 * first_fail / max(len(js), 1):.1f}%), still failing after retry {final_fail} "
             f"({100 * final_fail / max(len(js), 1):.1f}%), parsed only after closing a missing bracket {repaired} "
             f"({100 * repaired / max(len(js), 1):.1f}%).", "",
             "| task | calls | mean s | max s | mean prompt chars | mean output chars | JSON fail after retry |",
             "|---|---|---|---|---|---|---|"]
    for task in sorted({c["task"] for c in calls}):
        cs = [c for c in calls if c["task"] == task]
        jf = sum(not j["final_ok"] for j in js if j["task"] == task)
        jn = sum(j["task"] == task for j in js)
        lines.append(f"| {task or '(none)'} | {len(cs)} | {statistics.mean(c['s'] for c in cs):.2f} | "
                     f"{max(c['s'] for c in cs):.2f} | {statistics.mean(c['prompt_chars'] for c in cs):.0f} | "
                     f"{statistics.mean(c['out_chars'] for c in cs):.0f} | {jf}/{jn} |")
    lines += ["", "| config | queries | LLM calls | calls/query | s/query |", "|---|---|---|---|---|"]
    for p in per_config:
        lines.append(f"| {p['config']} | {p['queries']} | {p['calls']} | {p['calls'] / p['queries']:.1f} | "
                     f"{p['s_per_query']:.1f} |")
    report = "\n".join(lines)
    print(report)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps({"backend": kind, "model": str(model), "gpu": gpu, "load_s": load_s,
                                     "per_config": per_config, "calls": calls, "json": js}, indent=1))
    print(f"\nraw per-call log written to {out}")
    return 0


if __name__ == "__main__":  # python -m claimcheck.llm --smoke vllm  |  python -m claimcheck.llm --speed vllm [--n 50]
    import argparse
    ap = argparse.ArgumentParser(prog="python -m claimcheck.llm")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--smoke", metavar="BACKEND", nargs="?", const="mock", choices=["mock", "vllm", "transformers"])
    mode.add_argument("--speed", metavar="BACKEND", nargs="?", const="mock", choices=["mock", "vllm", "transformers"])
    ap.add_argument("--n", type=int, default=50, help="--speed: minimum number of LLM calls to time")
    ap.add_argument("--configs", default="L4,L8", help="--speed: configs to run, in order, until --n calls")
    ap.add_argument("--data-dir", default="tests/fixtures", help="--speed: data with a dev split")
    ap.add_argument("--out", default="results/speed_raw.json", help="--speed: raw per-call log")
    a = ap.parse_args()
    if a.smoke:
        sys.exit(smoke(a.smoke))
    sys.exit(speed(a.speed, a.n, a.configs, a.data_dir, a.out))
