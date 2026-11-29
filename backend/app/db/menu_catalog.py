"""Curated 18-item Indian campus canteen menu catalog."""

from __future__ import annotations

from typing import TypedDict


class CatalogItemDef(TypedDict):
    """Structured definition for seeding a MenuItem."""

    slug: str
    name: str
    category: str
    price_inr: int
    prep_minutes: int
    complexity_weight: int
    aliases: list[str]
    allowed_modifiers: list[str]


CANTEEN_MENU_CATALOG: list[CatalogItemDef] = [
    {
        "slug": "masala-dosa",
        "name": "Masala Dosa",
        "category": "South Indian",
        "price_inr": 65,
        "prep_minutes": 8,
        "complexity_weight": 4,
        "aliases": ["masala dosa", "dosa", "masala dose", "md", "dosaa"],
        "allowed_modifiers": ["crispy", "less_oil", "extra_sambhar", "parcel"],
    },
    {
        "slug": "plain-dosa",
        "name": "Plain Dosa",
        "category": "South Indian",
        "price_inr": 50,
        "prep_minutes": 6,
        "complexity_weight": 3,
        "aliases": ["plain dosa", "sada dosa", "saada dosa", "paper dosa"],
        "allowed_modifiers": ["crispy", "less_oil", "parcel"],
    },
    {
        "slug": "idli-sambar",
        "name": "Idli Sambar (2 pcs)",
        "category": "South Indian",
        "price_inr": 45,
        "prep_minutes": 3,
        "complexity_weight": 2,
        "aliases": ["idli", "idli sambar", "idli sambhar", "idly"],
        "allowed_modifiers": ["extra_sambhar", "extra_chutney", "parcel"],
    },
    {
        "slug": "medu-vada",
        "name": "Medu Vada (2 pcs)",
        "category": "South Indian",
        "price_inr": 50,
        "prep_minutes": 4,
        "complexity_weight": 2,
        "aliases": ["medu vada", "vada", "wada", "medu wada"],
        "allowed_modifiers": ["crispy", "extra_sambhar", "parcel"],
    },
    {
        "slug": "samosa",
        "name": "Samosa (2 pcs)",
        "category": "Snacks & Street",
        "price_inr": 30,
        "prep_minutes": 2,
        "complexity_weight": 1,
        "aliases": ["samosa", "samose", "samosas", "samoosa"],
        "allowed_modifiers": ["extra_chutney", "no_chutney", "spicy", "parcel"],
    },
    {
        "slug": "vada-pav",
        "name": "Vada Pav",
        "category": "Snacks & Street",
        "price_inr": 25,
        "prep_minutes": 2,
        "complexity_weight": 1,
        "aliases": ["vada pav", "wada pav", "vadapav", "wadapav"],
        "allowed_modifiers": ["extra_chutney", "spicy", "less_spicy", "parcel"],
    },
    {
        "slug": "paneer-roll",
        "name": "Paneer Roll",
        "category": "Snacks & Street",
        "price_inr": 80,
        "prep_minutes": 7,
        "complexity_weight": 4,
        "aliases": ["paneer roll", "paneer wrap", "paneer frankie", "frankie"],
        "allowed_modifiers": ["spicy", "less_spicy", "no_onion", "parcel"],
    },
    {
        "slug": "veg-maggi",
        "name": "Veg Maggi",
        "category": "Snacks & Street",
        "price_inr": 45,
        "prep_minutes": 5,
        "complexity_weight": 2,
        "aliases": ["maggi", "veg maggi", "maggie", "masala maggi"],
        "allowed_modifiers": ["spicy", "soupy", "dry", "parcel"],
    },
    {
        "slug": "cheese-maggi",
        "name": "Cheese Maggi",
        "category": "Snacks & Street",
        "price_inr": 60,
        "prep_minutes": 6,
        "complexity_weight": 3,
        "aliases": ["cheese maggi", "cheesy maggi", "cheese maggie"],
        "allowed_modifiers": ["spicy", "extra_cheese", "parcel"],
    },
    {
        "slug": "veg-grilled-sandwich",
        "name": "Veg Grilled Sandwich",
        "category": "Snacks & Street",
        "price_inr": 60,
        "prep_minutes": 5,
        "complexity_weight": 3,
        "aliases": ["sandwich", "veg sandwich", "grilled sandwich", "cheese sandwich"],
        "allowed_modifiers": ["crispy", "extra_cheese", "less_spicy", "parcel"],
    },
    {
        "slug": "aloo-paratha",
        "name": "Aloo Paratha",
        "category": "Meals & Combos",
        "price_inr": 55,
        "prep_minutes": 7,
        "complexity_weight": 4,
        "aliases": ["aloo paratha", "paratha", "alu paratha", "aaloo paratha"],
        "allowed_modifiers": ["extra_butter", "less_oil", "extra_curd", "parcel"],
    },
    {
        "slug": "chole-bhature",
        "name": "Chole Bhature",
        "category": "Meals & Combos",
        "price_inr": 85,
        "prep_minutes": 8,
        "complexity_weight": 5,
        "aliases": ["chole bhature", "chhole bhature", "chole", "cb"],
        "allowed_modifiers": ["spicy", "less_oil", "no_onion", "parcel"],
    },
    {
        "slug": "rajma-chawal",
        "name": "Rajma Chawal",
        "category": "Meals & Combos",
        "price_inr": 75,
        "prep_minutes": 4,
        "complexity_weight": 2,
        "aliases": ["rajma chawal", "rajma rice", "rajma"],
        "allowed_modifiers": ["half", "no_onion", "parcel"],
    },
    {
        "slug": "veg-fried-rice",
        "name": "Veg Fried Rice",
        "category": "Meals & Combos",
        "price_inr": 80,
        "prep_minutes": 6,
        "complexity_weight": 3,
        "aliases": ["fried rice", "veg fried rice", "rice"],
        "allowed_modifiers": ["spicy", "less_oil", "half", "parcel"],
    },
    {
        "slug": "pav-bhaji",
        "name": "Pav Bhaji",
        "category": "Meals & Combos",
        "price_inr": 75,
        "prep_minutes": 6,
        "complexity_weight": 3,
        "aliases": ["pav bhaji", "pao bhaji", "pavbhaji"],
        "allowed_modifiers": ["extra_butter", "spicy", "no_onion", "parcel"],
    },
    {
        "slug": "masala-chai",
        "name": "Masala Chai",
        "category": "Beverages",
        "price_inr": 15,
        "prep_minutes": 2,
        "complexity_weight": 1,
        "aliases": ["chai", "cutting chai", "masala chai", "tea", "adrak chai", "chay"],
        "allowed_modifiers": ["less_sugar", "no_sugar", "extra_ginger", "parcel"],
    },
    {
        "slug": "cold-coffee",
        "name": "Cold Coffee",
        "category": "Beverages",
        "price_inr": 50,
        "prep_minutes": 3,
        "complexity_weight": 2,
        "aliases": ["cold coffee", "iced coffee", "coffee", "cold coffe"],
        "allowed_modifiers": ["less_sugar", "less_ice", "extra_strong", "parcel"],
    },
    {
        "slug": "fresh-lime-soda",
        "name": "Fresh Lime Soda",
        "category": "Beverages",
        "price_inr": 35,
        "prep_minutes": 2,
        "complexity_weight": 1,
        "aliases": ["lime soda", "nimbu pani", "nimbu soda", "lemon soda", "fresh lime"],
        "allowed_modifiers": ["sweet", "salted", "mix", "less_ice"],
    },
]
