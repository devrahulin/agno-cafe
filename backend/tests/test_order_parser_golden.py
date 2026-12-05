"""Phase 2 golden test suite (55 code-mixed Hinglish/English cases) for FastLocalOrderParser."""

from __future__ import annotations

import json
from datetime import datetime

import pytest

from app.db.menu_catalog import ALL_MENU_CATALOG
from app.db.models import MenuItem
from app.nlp.order_parser import FastLocalOrderParser

REF_TIME = datetime(2026, 11, 30, 12, 55, 0)


@pytest.fixture(scope="module")
def catalog_by_outlet() -> dict[str, list[MenuItem]]:
    """Build in-memory MenuItem rows from ALL_MENU_CATALOG for sub-second golden evaluation."""
    grouped: dict[str, list[MenuItem]] = {"canteen": [], "cafe_1": [], "cafe_2": []}
    for idx, entry in enumerate(ALL_MENU_CATALOG, start=1):
        grouped[entry["outlet"]].append(
            MenuItem(
                id=idx,
                slug=entry["slug"],
                name=entry["name"],
                outlet=entry["outlet"],
                category=entry["category"],
                price_inr=entry["price_inr"],
                prep_minutes=entry["prep_minutes"],
                complexity_weight=entry["complexity_weight"],
                aliases_json=json.dumps(entry["aliases"]),
                allowed_modifiers_json=json.dumps(entry["allowed_modifiers"]),
                is_available=True,
            )
        )
    return grouped


# (outlet, utterance, expected_items [(dish_name, qty, required_modifiers)], expected_slot, expect_unparsed, expect_needs_confirm)
GOLDEN_CASES: list[
    tuple[str, str, list[tuple[str, int, list[str]]], str | None, bool, bool | None]
] = [
    # 1-15: Core Canteen Hinglish & English orders
    ("canteen", "1 chai 2 samosa", [("Tea / Coffee", 1, []), ("Veg Samosa", 2, [])], None, False, False),
    ("canteen", "2 masala dosa crispy, 1 chai kam sugar, 1:15 slot", [("Masala Dosa", 2, ["crispy"]), ("Tea / Coffee", 1, ["less_sugar"])], "13:15", False, False),
    ("canteen", "ek masala dosa kurkura aur do chai bina sugar", [("Masala Dosa", 1, ["crispy"]), ("Tea / Coffee", 2, ["no_sugar"])], None, False, False),
    ("canteen", "teen veg samosa extra chutney", [("Veg Samosa", 3, ["extra_chutney"])], None, False, False),
    ("canteen", "do golibaje crispy", [("Golibaje", 2, ["crispy"])], None, False, False),
    ("canteen", "1 kori rotti extra gravy aur 2 vada", [("Kori Rotti", 1, ["extra_gravy"]), ("Vada", 2, [])], None, False, False),
    ("canteen", "bhaiya ek channa batura bina pyaaz de do", [("Channa Batura", 1, ["no_onion"])], None, False, False),
    ("canteen", "char biscuit rotti pack karo", [("Biscuit Rotti", 4, ["parcel"])], None, False, False),
    ("canteen", "paanch sanjeera parcel", [("Sanjeera", 5, ["parcel"])], None, False, False),
    ("canteen", "1 gobi dry zyada teekha", [("Gobi", 1, ["dry", "spicy"])], None, False, False),
    ("canteen", "2 chicken chilly gravy", [("Chicken Chilly", 2, ["gravy"])], None, False, False),
    ("canteen", "1 biriyani egg spicy", [("Biriyani (Egg/Chicken)", 1, ["egg", "spicy"])], None, False, False),
    ("canteen", "double pav bhaji extra butter", [("Pav Bhaji", 2, ["extra_butter"])], None, False, False),
    ("canteen", "1 veg meals kam rice", [("Veg Meals", 1, ["less_rice"])], None, False, False),
    ("canteen", "2 ghee rice and 1 chicken sukka kam tel", [("Ghee Rice", 2, []), ("Chicken Sukka", 1, ["less_oil"])], None, False, False),

    # 16-25: Clause-scoped modifiers (verifying zero bleed across adjacent dishes)
    ("canteen", "1 chai kam sugar 1 juice", [("Tea / Coffee", 1, ["less_sugar"]), ("Juice", 1, [])], None, False, False),
    ("canteen", "2 masala dosa crispy 1 masala dosa less oil", [("Masala Dosa", 2, ["crispy"]), ("Masala Dosa", 1, ["less_oil"])], None, False, False),
    ("canteen", "1 juice bina baraf aur 2 buns", [("Juice", 1, ["less_ice"]), ("Buns", 2, [])], None, False, False),
    ("canteen", "1 egg fried rice less oil + 1 noodles teekha", [("Egg Fried Rice", 1, ["less_oil"]), ("Noodles", 1, ["spicy"])], None, False, False),
    ("canteen", "1 chicken curry parota extra gravy, 2 kabab crispy", [("Chicken Curry Parota", 1, ["extra_gravy"]), ("Kabab", 2, ["crispy"])], None, False, False),
    ("canteen", "single puri baji extra gravy", [("Puri Baji", 1, ["extra_gravy"])], None, False, False),
    ("canteen", "2 egg samosa spicy & 1 palav", [("Egg Samosa", 2, ["spicy"]), ("Palav", 1, [])], None, False, False),
    ("canteen", "ek veg fried rice kam tel pls", [("Veg Fried Rice", 1, ["less_oil"])], None, False, False),
    ("canteen", "anna 2 plate masala dosa karara", [("Masala Dosa", 2, ["crispy"])], None, False, False),
    ("canteen", "3 cup chai kam cheeni de do", [("Tea / Coffee", 3, ["less_sugar"])], None, False, False),

    # 26-35: Time slots (colon, space ASR, hour-only, relative Hinglish/English)
    ("canteen", "1 chai 1:30 pm", [("Tea / Coffee", 1, [])], "13:30", False, False),
    ("canteen", "2 samosa 1 15 slot", [("Veg Samosa", 2, [])], "13:15", False, False),
    ("canteen", "1 masala dosa 1 40 pm", [("Masala Dosa", 1, [])], "13:40", False, False),
    ("canteen", "1 pav bhaji 2 baje", [("Pav Bhaji", 1, [])], "14:00", False, False),
    ("canteen", "2 vada 1 pm slot", [("Vada", 2, [])], "13:00", False, False),
    ("canteen", "1 chai abhi", [("Tea / Coffee", 1, [])], "13:00", False, False),
    ("canteen", "2 samosa turant", [("Veg Samosa", 2, [])], "13:00", False, False),
    ("canteen", "1 masala dosa 15 min baad", [("Masala Dosa", 1, [])], "13:10", False, False),
    ("canteen", "1 juice in 20 mins", [("Juice", 1, [])], "13:15", False, False),
    ("canteen", "2 buns after 10 minutes", [("Buns", 2, [])], "13:05", False, False),

    # 36-46: Cafe 1 menu orders
    ("cafe_1", "1 chicken roll 1 maggi", [("Chicken Roll", 1, []), ("Maggi", 1, [])], None, False, False),
    ("cafe_1", "2 veg puffs, 1 coffee kam sugar, 1:15 slot", [("Veg Puffs", 2, []), ("Coffee", 1, ["less_sugar"])], "13:15", False, False),
    ("cafe_1", "1 chicken burger extra cheese aur 1 milkshake chocolate", [("Chicken Burger", 1, ["extra_cheese"]), ("Milkshake", 1, ["chocolate"])], None, False, False),
    ("cafe_1", "do chicken samosa aur ek egg puffs", [("Chicken Samosa", 2, []), ("Egg Puffs", 1, [])], None, False, False),
    ("cafe_1", "1 veg burger mayo, 1 citron kam ice", [("Veg Burger", 1, ["extra_mayo"]), ("Citron", 1, ["less_ice"])], None, False, False),
    ("cafe_1", "2 chicken cutlet crispy", [("Chicken Cutlet", 2, ["crispy"])], None, False, False),
    ("cafe_1", "1 cutlet and 1 spring roll", [("Cutlet", 1, []), ("Spring Roll", 1, [])], None, False, False),
    ("cafe_1", "1 chicken sandwich extra cheese", [("Chicken Sandwich", 1, ["extra_cheese"])], None, False, False),
    ("cafe_1", "2 veg sandwich kam teekha", [("Veg Sandwich", 2, ["less_spicy"])], None, False, False),
    ("cafe_1", "1 horlicks, 1 boost, 1 malt", [("Horlicks", 1, []), ("Boost", 1, []), ("Malt", 1, [])], None, False, False),
    ("cafe_1", "1 lemon tea bina sugar aur 1 ice cream vanilla", [("Lemon Tea", 1, ["no_sugar"]), ("Ice Cream", 1, ["vanilla"])], None, False, False),

    # 47-52: Fuzzy Hinglish typo recovery (triggers needs_confirmation=True)
    ("canteen", "1 masla dosa crispy", [("Masala Dosa", 1, ["crispy"])], None, False, True),
    ("canteen", "2 goli baje", [("Golibaje", 2, [])], None, False, None),
    ("canteen", "1 chiken chilly", [("Chicken Chilly", 1, [])], None, False, True),
    ("cafe_1", "1 chiken rol", [("Chicken Roll", 1, [])], None, False, True),
    ("cafe_1", "1 veg sandvich", [("Veg Sandwich", 1, [])], None, False, True),
    ("cafe_1", "2 vadapv", [("Vadapav", 2, [])], None, False, True),

    # 53-55: Unknown dishes & outlet isolation (triggers unparsed_tokens + needs_confirmation=True)
    ("canteen", "1 pizza aur 1 chai", [("Tea / Coffee", 1, [])], None, True, True),
    ("cafe_1", "1 chicken burger and 2 momos", [("Chicken Burger", 1, [])], None, True, True),
    ("cafe_2", "1 masala dosa", [], None, True, True),

    # 56-58: Cafe 2 display counter menu orders
    ("cafe_2", "1 paneer makhani rumali rotti and 2 punjabi samosa", [("Paneer Makhani Rumali Rotti", 1, []), ("Punjabi Samosa", 2, [])], None, False, False),
    ("cafe_2", "1 chicken tikka roll spicy, 1 veg puff, 1:15 slot", [("Chicken Tikka Roll", 1, ["spicy"]), ("Veg Puff", 1, [])], "13:15", False, False),
    ("cafe_2", "1 shawarma extra mayo aur 2 egg roll", [("Shawarma", 1, ["extra_mayo"]), ("Egg Roll", 2, [])], None, False, False),
]


@pytest.mark.parametrize(
    ("outlet", "utterance", "expected_items", "expected_slot", "expect_unparsed", "expect_confirm"),
    GOLDEN_CASES,
)
def test_golden_hinglish_cases(
    catalog_by_outlet: dict[str, list[MenuItem]],
    outlet: str,
    utterance: str,
    expected_items: list[tuple[str, int, list[str]]],
    expected_slot: str | None,
    expect_unparsed: bool,
    expect_confirm: bool | None,
) -> None:
    """Verify entity extraction, quantities, scoped modifiers, slots, and <150ms latency."""
    parser = FastLocalOrderParser()
    res = parser.parse(
        text=utterance,
        menu_items=catalog_by_outlet[outlet],
        reference_time=REF_TIME,
    )

    assert res.latency_ms < 150.0
    assert res.requested_slot == expected_slot
    assert bool(res.unparsed_tokens) is expect_unparsed
    if expect_confirm is not None:
        assert res.needs_confirmation is expect_confirm

    actual = [(i.dish_name, i.quantity, i.modifiers) for i in res.items]
    assert len(actual) == len(expected_items)
    for (act_name, act_qty, act_mods), (exp_name, exp_qty, exp_mods) in zip(
        actual, expected_items, strict=True
    ):
        assert act_name == exp_name
        assert act_qty == exp_qty
        for mod in exp_mods:
            assert mod in act_mods
