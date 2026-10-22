"""Taste Profile + occasion elicitation (flags M, O). Owner: P3.

clarify_check(llm, message, profile) -> (is_vague, question)   O: ask when STYLE or OCCASION is unclear
update_taste(llm, profile, message)  -> TasteProfile           M: fold the new message into the structured memory
Memory is a small JSON record per shopper, NOT a vector store.
"""
from __future__ import annotations

from .llm import LLMClient
from .schemas import TasteProfile

CLARIFY = """[[TASK:clarify_check]]
A shopper wrote the message below. Known about them so far: {known}.
Decide whether you still lack BOTH (a) a style/fit preference and (b) the occasion, such that a good recommendation
would be a guess. If the request already contains enough (e.g. a clear occasion OR clear style plus concrete
constraints), it is NOT vague. If vague, write ONE short friendly question asking about occasion and/or style.
Reply with ONLY JSON: {{"vague":true|false,"question":"..."}}

MESSAGE: {message}"""

UPDATE = """[[TASK:taste_update]]
Update this shopper's taste profile from their latest message. Keep only things they clearly expressed. Likes and
dislikes are short phrases (e.g. "plain black", "logos"). Occasion is e.g. "casual", "party", "office" or null.
Current profile: {profile}

MESSAGE: {message}

Reply with ONLY JSON: {{"likes":[],"dislikes":[],"style_notes":[],"occasion":null,"confidence":0.0-1.0}}"""


def _known(p: TasteProfile) -> str:
    bits = []
    if p.likes:
        bits.append("likes " + ", ".join(p.likes))
    if p.dislikes:
        bits.append("dislikes " + ", ".join(p.dislikes))
    if p.occasion:
        bits.append("occasion " + p.occasion)
    return "; ".join(bits) or "nothing"


def clarify_check(llm: LLMClient, message: str, profile: TasteProfile):
    data = llm.generate_json(CLARIFY.format(known=_known(profile), message=message))
    if not isinstance(data, dict):
        return False, None
    return bool(data.get("vague")), (data.get("question") or None) if data.get("vague") else None


def update_taste(llm: LLMClient, profile: TasteProfile, message: str) -> TasteProfile:
    data = llm.generate_json(UPDATE.format(profile=profile.to_dict(), message=message))
    if not isinstance(data, dict):
        return profile

    def merge(old, new):
        out = list(old)
        for x in new if isinstance(new, list) else []:
            if isinstance(x, str) and x and x not in out:
                out.append(x)
        return out

    try:
        conf = float(data.get("confidence", profile.confidence))
    except (TypeError, ValueError):
        conf = profile.confidence
    return TasteProfile(shopper_id=profile.shopper_id, likes=merge(profile.likes, data.get("likes")),
                        dislikes=merge(profile.dislikes, data.get("dislikes")),
                        style_notes=merge(profile.style_notes, data.get("style_notes")),
                        occasion=data.get("occasion") or profile.occasion, confidence=conf)
