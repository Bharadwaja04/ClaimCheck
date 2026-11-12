import json

import pytest

from claimcheck.eval.score_claims import fact_from_listing, judge_claim, model_text
from claimcheck.llm import LLMClient
from claimcheck.schemas import Listing, ReviewPassage

SWEATER = Listing(listing_id="L1", title="Blizzard Bay Men's White Chicken Sweater, Green, Small", brand="blizzard bay", price=27.93)
SHIRT = Listing(listing_id="L2", title="FORBUSITE Men's Short Sleeve T-Shirts with Pocket - Slim Fit - V Neck - Soft Striped",
                brand="forbusite", price=14.99)
PANTS = Listing(listing_id="L3", title="Under Moments Pants (UM2637) Beige, L", brand="under moments", price=8.9)


# real claims the judge model got wrong in the official L4 dev run
@pytest.mark.parametrize("claim, l, verdict", [
    ("The sweater is from Blizzard Bay.", SWEATER, "support"),
    ("The sweater is green.", SWEATER, "support"),
    ("The shirt is from FORBUSITE.", SHIRT, "support"),
    ("The shirt is slim fit.", SHIRT, "support"),
    ("The shirt has a V neck.", SHIRT, "support"),
    ("The shirt is a men's short sleeve T-shirt.", SHIRT, "support"),
    ("The pants are size L.", PANTS, "support"),
    ("The price is $14.99.", SHIRT, "support"),
    ("The sweater costs $19.99.", SWEATER, "contradict"),
    ("The shirt costs under $20.", SHIRT, "support"),
    ("The shirt costs under $10.", SHIRT, "contradict"),
    ("The shirt is not from zeagoo.", SHIRT, "support"),
    ("The shirt is not from Forbusite.", SHIRT, "contradict"),
])
def test_code_settles_listing_facts(claim, l, verdict):
    assert fact_from_listing(claim, l) == verdict


@pytest.mark.parametrize("claim", [
    "The shirt is soft.",                     # "Soft" is in the title: marketing must not prove an experience
    "The shirt fits well.",
    "The sweater is high quality.",
    "The sweater has excellent reviews.",
    "The sweater is made of wool.",           # not in the listing: the model decides, code never contradicts it
    "The shirt is rated 4.5.",
])
def test_code_leaves_the_rest_to_the_judge(claim):
    assert fact_from_listing(claim, SHIRT if "shirt" in claim else SWEATER) is None


class Fake(LLMClient):
    name = "fake"

    def __init__(self, reply):
        super().__init__()
        self.reply = reply

    def _generate(self, prompt, max_tokens, temperature):
        return json.dumps(self.reply)


REVIEWS = [ReviewPassage(review_id=f"L2-{i}", listing_id="L2", text="nice shirt") for i in range(3)]


def test_listing_fact_needs_no_model_call():
    judge = Fake({})
    out = judge_claim(judge, "The shirt is from FORBUSITE.", SHIRT, REVIEWS)
    assert out["judged"] == "supported" and out["decided_by"] == "listing" and judge.calls == 0


def test_experience_claim_uses_the_majority_rule():
    judge = Fake({"r1": "support", "r2": "support", "r3": "contradict"})
    out = judge_claim(judge, "The shirt fits well.", SHIRT, REVIEWS)
    assert out["judged"] == "supported" and out["decided_by"] == "reviews" and judge.calls == 1


def test_real_split_on_experience_is_unsupported():
    judge = Fake({"r1": "support", "r2": "contradict", "r3": "none"})
    assert judge_claim(judge, "The shirt fits well.", SHIRT, REVIEWS)["judged"] == "unsupported"


def test_statement_about_reviews_goes_to_the_judge_prompt():
    judge = Fake({"verdict": "contradict", "confidence": 0.9})
    out = judge_claim(judge, "The shirt has excellent reviews.", SHIRT, REVIEWS)
    assert out["judged"] == "contradicted" and out["decided_by"] == "model"


# v2.6: the judge reads what the model said, not the header the pipeline prints from the listing
@pytest.mark.parametrize("final_text, expected", [
    ("I recommend Blizzard Bay Men's White Chicken Sweater, Green, Small (brand: blizzard bay, price: $27.93).", ""),
    ("I recommend Basics Fold Over Rayon Maxi Skirt (Large, Black) (brand: basics, price: $8.01). It has soft material.",
     "It has soft material."),
    ("I recommend Basics Skirt (brand: basics, price: $8.01). It is soft. Trade-off: costs less, rating is lower.",
     "It is soft."),
    ("The BBY Women's High Waisted Yoga Pants are the best fit. They are black.",
     "The BBY Women's High Waisted Yoga Pants are the best fit. They are black."),
    ("", ""),
])
def test_model_text_drops_the_printed_header_and_tradeoff(final_text, expected):
    assert model_text(final_text) == expected
