"""Gender filter: an extension added AFTER the freeze. Off by default, so the frozen runs are unchanged."""
from claimcheck.constraints import check_listing, filter_listings, parse_constraints
from claimcheck.schemas import ConstraintSet, Listing
from claimcheck.textutil import listing_gender, parse_gender


def L(title):
    return Listing(listing_id="x", title=title, price=10.0, category="tshirt", colors=["red"])


def test_listing_gender():
    assert listing_gender("Gildan Men's Classic T-Shirt") == "men"
    assert listing_gender("Hanes Womens V-Neck Tee") == "women"
    assert listing_gender("Gildan Ladies Soft Style Short Sleeve") == "women"
    assert listing_gender("Unisex Cotton Tee") == "unisex"
    assert listing_gender("Men and Women Matching Shirts") == "unisex"
    assert listing_gender("Plain Cotton T-Shirt") == ""
    assert listing_gender("Womens Tee") == "women"          # 'women' must not count as 'men'


def test_parse_gender():
    assert parse_gender("red cotton t-shirt for men under 20 dollars") == ["men"]
    assert parse_gender("a dress for women") == ["women"]
    assert parse_gender("a gift for my dad, a casual shirt") == ["men"]
    assert parse_gender("a shirt for her") == ["women"]
    assert parse_gender("shirts for men and women") == []     # both named: no filter
    assert parse_gender("not for men, a blue shirt") == []    # negated: no filter
    assert parse_gender("a blue shirt under $22") == []


def test_off_by_default():
    cs = parse_constraints("red cotton t-shirt for men under 20 dollars")
    assert cs.genders_include == []
    assert "gender" not in cs.active_types()


def test_on_filters_opposite_gender():
    cs = parse_constraints("red t-shirt for men under $20", genders=True)
    assert cs.genders_include == ["men"] and "gender" in cs.active_types()
    ls = [L("Men's Red Tee"), L("Women's Red Tee"), L("Unisex Red Tee"), L("Red Tee")]
    kept = [l.title for l in filter_listings(ls, cs)]
    assert kept == ["Men's Red Tee", "Unisex Red Tee", "Red Tee"]
    assert check_listing(L("Women's Red Tee"), cs)["gender"] is False


def test_gold_constraints_unchanged():
    # scorer builds ConstraintSet from gold dicts that have no gender key
    cs = ConstraintSet.from_dict({"max_price": 20})
    assert cs.genders_include == [] and cs.active_types() == ["price"]
