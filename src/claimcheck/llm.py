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
    name = "vllm"

    def __init__(self, model: str = "Qwen/Qwen2.5-7B-Instruct-AWQ", max_model_len: int = 8192):
        super().__init__()
        from vllm import LLM  # lazy import: only on the GPU box
        self.llm = LLM(model=model, quantization="awq", max_model_len=max_model_len, dtype="half",
                       gpu_memory_utilization=0.90)
        self.model = model

    def _generate(self, prompt: str, max_tokens: int, temperature: float) -> str:
        from vllm import SamplingParams
        msgs = [{"role": "user", "content": prompt}]
        out = self.llm.chat(msgs, SamplingParams(temperature=temperature, max_tokens=max_tokens, seed=0))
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
        msgs = [{"role": "user", "content": prompt}]
        ids = self.tok.apply_chat_template(msgs, add_generation_prompt=True, return_tensors="pt").to(self.model.device)
        gen = self.model.generate(ids, max_new_tokens=max_tokens, do_sample=temperature > 0,
                                  temperature=temperature or None)
        return self.tok.decode(gen[0][ids.shape[1]:], skip_special_tokens=True)


def make_llm(kind: str, **kw) -> LLMClient:
    if kind == "mock":
        return MockLLM()
    if kind == "vllm":
        return VLLMClient(**kw)
    if kind == "transformers":
        return TransformersClient(**kw)
    raise ValueError(f"unknown llm backend {kind}")


if __name__ == "__main__":  # python -m claimcheck.llm --smoke vllm
    import sys
    kind = sys.argv[2] if len(sys.argv) > 2 else "mock"
    c = make_llm(kind)
    print(c.generate('[[TASK:clarify_check]]\nMESSAGE: hi\nReply JSON {"vague":bool,"question":str}'))
