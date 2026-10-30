import pytest

from claimcheck.verify import claim_kind


# real claims and answer sentences from the 26/27 Oct dev runs (docs/PROMPT_LOG.md, v2.3 and v2.4)
@pytest.mark.parametrize("text, kind", [
    ("These shorts fit great.", "experience"),
    ("It is made from hypoallergenic, light, and warm alpaca wool.", "experience"),
    ("This Milumia shirt fits true to size and is made of 100% Polyester.", "experience"),   # v2.4: fit beats the %
    ("It is made from a comfortable blend of 60% cotton and 40% polyester.", "experience"),
    ("It is made of 100% cotton for comfort.", "experience"),
    ("It is made of 100% cotton.", "fact"),
    ("It is made of 100% cotton and is machine washable.", "fact"),     # care label, not an experience
    ("It is light blue and 100% polyester.", "fact"),
    ("The shirt is from GAP.", "fact"),
    ("It is black.", "fact"),
    ("It fits your budget.", "opinion"),
    ("It is made of 100% cotton and fits the red color requirement perfectly.", "opinion"),
    ("Multiple reviews praise their fit.", "reviews"),
])
def test_claim_kind(text, kind):
    assert claim_kind(text) == kind
