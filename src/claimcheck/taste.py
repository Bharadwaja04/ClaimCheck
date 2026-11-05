"""Taste Profile + occasion elicitation (flags M, O). Owner: P3.

clarify_check(llm, message, profile) -> (is_vague, question)   O: ask when STYLE or OCCASION is unclear
update_taste(llm, profile, message)  -> TasteProfile           M: fold the new message into the structured memory
Memory is a small JSON record per shopper, NOT a vector store.
"""
from __future__ import annotations

import re

from .llm import LLMClient
from .schemas import TasteProfile
from .textutil import detect_categories, tokenize

CLARIFY = """[[TASK:clarify_check]]
A shopper wrote the message below. Known about them so far: {known}.
Decide whether you still lack BOTH (a) a style/fit preference and (b) the occasion, such that a good recommendation
would be a guess. If the request already contains enough (e.g. a clear occasion OR clear style plus concrete
constraints), it is NOT vague. If vague, write ONE short friendly question asking about occasion and/or style.
Reply with ONLY JSON: {{"vague":true|false,"question":"..."}}

MESSAGE: {message}"""

# v1 (2026-11-05): on real dev data v0 put "gym" and "everyday" in likes with occasion null, and missed "nothing flashy"
UPDATE = """[[TASK:taste_update]]
Update this shopper's taste profile from their latest message. Keep only things they clearly expressed. Likes and
dislikes are short phrases (e.g. "plain black", "logos"). Occasion is where or when they will wear it, or null.
Things they do not want go in dislikes: "nothing shiny" means dislikes ["shiny"].
Example (a different shopper): "I need a coat for work, plain dark colours, nothing shiny" ->
{{"likes":["plain dark colours"],"dislikes":["shiny"],"style_notes":[],"occasion":"work","confidence":0.9}}
Current profile: {profile}

MESSAGE: {message}

Reply with ONLY JSON: {{"likes":[],"dislikes":[],"style_notes":[],"occasion":null,"confidence":0.0-1.0}}"""


DEFAULT_QUESTION = "What is the occasion, and what style do you like?"
_NO_OCCASION = frozenset(("", "null", "none", "n/a", "na", "unknown", "unspecified", "not specified"))
_OCCASION_WORDS = frozenset("gym everyday party work office wedding beach date vacation travel running yoga".split())
_FOR_OCCASION = re.compile(r"\bfor (?:the |a |an |my )?(" + "|".join(sorted(_OCCASION_WORDS)) + r")\b", re.I)


def _known(p: TasteProfile) -> str:
    bits = []
    if p.likes:
        bits.append("likes " + ", ".join(p.likes))
    if p.dislikes:
        bits.append("dislikes " + ", ".join(p.dislikes))
    if p.style_notes:
        bits.append("style " + ", ".join(p.style_notes))
    if p.occasion:
        bits.append("occasion " + p.occasion)
    return "; ".join(bits) or "nothing"


def clarify_check(llm: LLMClient, message: str, profile: TasteProfile):
    # v1 (2026-11-05): the model asked on 11 of 63 dev requests that name a product ("I want a shirt under $16"); a request
    # that names a clothing type can be answered, so only the others reach the model
    if detect_categories(message):
        return False, None
    data = llm.generate_json(CLARIFY.format(known=_known(profile), message=message))
    if not isinstance(data, dict):
        return False, None
    vague = data.get("vague")
    if isinstance(vague, str):                # bool("false") would be True
        vague = vague.strip().lower() == "true"
    if not vague:
        return False, None
    question = data.get("question")
    return True, question.strip() if isinstance(question, str) and question.strip() else DEFAULT_QUESTION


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

    occasion = data.get("occasion")
    occasion = occasion.strip() if isinstance(occasion, str) and occasion.strip().lower() not in _NO_OCCASION else None
    new_likes, new_dislikes = merge([], data.get("likes")), merge([], data.get("dislikes"))
    if not occasion:      # the model missed "gym" and "everyday" with both prompt versions; a word in likes stays there
        said = _FOR_OCCASION.search(message or "")
        occasion = said.group(1).lower() if said else next((w for x in new_likes for w in tokenize(x) if w in _OCCASION_WORDS), None)
    try:
        conf = float(data.get("confidence", profile.confidence))
    except (TypeError, ValueError):
        conf = profile.confidence
    # the latest message wins: something they now dislike is no longer a like, and the other way round
    return TasteProfile(shopper_id=profile.shopper_id,
                        likes=merge([x for x in profile.likes if x not in new_dislikes], new_likes),
                        dislikes=merge([x for x in profile.dislikes if x not in new_likes], new_dislikes),
                        style_notes=merge(profile.style_notes, data.get("style_notes")),
                        occasion=occasion or profile.occasion, confidence=conf)
