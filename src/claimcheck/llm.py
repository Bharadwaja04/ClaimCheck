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
import re
from abc import ABC, abstractmethod

MODEL_ID = "Qwen/Qwen2.5-7B-Instruct"          # base weights; AWQ variant: Qwen/Qwen2.5-7B-Instruct-AWQ

_TASK = re.compile(r"^\[\[TASK:([a-z_]+)\]\]")


def task_of(prompt: str) -> str:
    m = _TASK.match(prompt.lstrip())
    return m.group(1) if m else ""


def extract_json(text: str):
    """Pull the first JSON object/array out of a model reply (handles ```json fences and chatter). None on failure."""
    if text is None:
        return None
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.S)
    for opener, closer in (("{", "}"), ("[", "]")):
        s = t.find(opener)
        e = t.rfind(closer)
        if s != -1 and e > s:
            try:
                return json.loads(t[s:e + 1])
            except json.JSONDecodeError:
                continue
    return None


class LLMClient(ABC):
    name = "abstract"

    def __init__(self):
        self.calls = 0

    @abstractmethod
    def _generate(self, prompt: str, max_tokens: int, temperature: float) -> str: ...

    def generate(self, prompt: str, max_tokens: int = 512, temperature: float = 0.0) -> str:
        self.calls += 1
        return self._generate(prompt, max_tokens, temperature)

    def generate_json(self, prompt: str, max_tokens: int = 512, retries: int = 1):
        """Returns parsed JSON or None. Retries once (same prompt, temperature 0 => usually identical, so the retry
        appends a reminder)."""
        out = extract_json(self.generate(prompt, max_tokens))
        if out is None and retries > 0:
            out = extract_json(self.generate(prompt + "\n\nReply with ONLY valid JSON.", max_tokens))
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
        if t in ("verify_claim", "judge_claim"):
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
    import time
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


if __name__ == "__main__":  # python -m claimcheck.llm --smoke vllm
    import sys
    args = sys.argv[1:]
    if args[:1] != ["--smoke"]:
        sys.exit("usage: python -m claimcheck.llm --smoke [mock|vllm|transformers]")
    sys.exit(smoke(args[1] if len(args) > 1 else "mock"))
