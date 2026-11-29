"""Phase 1 deterministic starter order parser behind OrderParserEngine.

Phase 2 upgrades this module with full Hinglish number-word normalization,
fuzzy alias disambiguation, multi-clause modifier scoping, and relative slot parsing.
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime

from app.db.models import MenuItem
from app.nlp.interfaces import OrderParserEngine
from app.schemas.nlp import ParsedOrderItem, ParseOrderResponse

_SLOT_RE = re.compile(
    r"\b(?P<hour>\d{1,2})\s*[:.]\s*(?P<minute>\d{2})\s*(?P<ampm>am|pm)?(?:\s*(?:slot|baje|pm|am))?\b",
    re.IGNORECASE,
)

_MODIFIER_ALIASES: dict[str, str] = {
    "crispy": "crispy",
    "kurkura": "crispy",
    "kam sugar": "less_sugar",
    "less sugar": "less_sugar",
    "no sugar": "no_sugar",
    "bina sugar": "no_sugar",
    "less oil": "less_oil",
    "kam oil": "less_oil",
    "kam tel": "less_oil",
    "extra spicy": "spicy",
    "teekha": "spicy",
    "spicy": "spicy",
    "less spicy": "less_spicy",
    "parcel": "parcel",
    "pack": "parcel",
    "half": "half",
    "extra cheese": "extra_cheese",
    "extra butter": "extra_butter",
    "less ice": "less_ice",
}

_NUMBER_WORDS: dict[str, int] = {
    "ek": 1,
    "one": 1,
    "a": 1,
    "do": 2,
    "two": 2,
    "teen": 3,
    "three": 3,
    "char": 4,
    "four": 4,
    "paanch": 5,
    "five": 5,
}


class StarterOrderParser:
    """Fast deterministic order parser for Phase 1 vertical-slice verification."""

    engine_mode: str = "fast_local"

    def parse(
        self,
        text: str,
        menu_items: list[MenuItem],
        reference_time: datetime | None = None,
    ) -> ParseOrderResponse:
        """Parse dish aliases, integer/Hinglish quantities, modifiers, and HH:MM slots."""
        t0 = time.perf_counter()
        normalized = re.sub(r"\s+", " ", text.strip().lower())

        requested_slot: str | None = None
        slot_match = _SLOT_RE.search(normalized)
        working = normalized
        if slot_match:
            hour = int(slot_match.group("hour"))
            minute = int(slot_match.group("minute"))
            ampm = (slot_match.group("ampm") or "").lower()
            if ampm == "pm" and hour < 12:
                hour += 12
            elif not ampm and 1 <= hour <= 6:
                # Campus afternoon break heuristic (1:15 -> 13:15)
                hour += 12
            minute_aligned = (minute // 5) * 5
            if 0 <= hour <= 23 and 0 <= minute_aligned <= 55:
                requested_slot = f"{hour:02d}:{minute_aligned:02d}"
            working = (
                working[: slot_match.start()] + " " + working[slot_match.end() :]
            ).strip()

        # Build alias list longest-first so "masala dosa" beats "dosa"
        alias_entries: list[tuple[str, MenuItem]] = []
        for dish in menu_items:
            if not dish.is_available:
                continue
            aliases = json.loads(dish.aliases_json)
            aliases.append(dish.name.lower())
            for alias in set(aliases):
                alias_entries.append((alias.lower(), dish))
        alias_entries.sort(key=lambda pair: len(pair[0]), reverse=True)

        clauses = [c.strip() for c in re.split(r"[,;+&]|\band\b|\baur\b", working) if c.strip()]
        parsed_items: list[ParsedOrderItem] = []
        unparsed_tokens: list[str] = []

        for clause in clauses:
            matched_in_clause = self._parse_clause(clause, alias_entries)
            if matched_in_clause:
                parsed_items.extend(matched_in_clause)
            else:
                cleaned_clause = re.sub(r"\b(slot|please|pls|bhai|bhaiya|karo|dena|de do)\b", "", clause).strip()
                if cleaned_clause:
                    unparsed_tokens.append(cleaned_clause)

        if parsed_items and not unparsed_tokens:
            overall_conf = round(
                sum(i.confidence for i in parsed_items) / len(parsed_items), 2
            )
        elif parsed_items:
            overall_conf = 0.68
        else:
            overall_conf = 0.25

        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        return ParseOrderResponse(
            intent="place_order" if parsed_items else "unknown",
            items=parsed_items,
            requested_slot=requested_slot,
            unparsed_tokens=unparsed_tokens,
            overall_confidence=overall_conf,
            needs_confirmation=overall_conf < 0.85 or bool(unparsed_tokens),
            latency_ms=latency_ms,
            engine_mode=self.engine_mode,
        )

    def _parse_clause(
        self,
        clause: str,
        alias_entries: list[tuple[str, MenuItem]],
    ) -> list[ParsedOrderItem]:
        """Extract one or more dishes inside a clause (e.g. '1 chai 2 samosa')."""
        matches: list[tuple[int, int, MenuItem, str]] = []
        occupied: list[tuple[int, int]] = []

        for alias, dish in alias_entries:
            pattern = re.compile(rf"\b{re.escape(alias)}\b")
            for m in pattern.finditer(clause):
                start, end = m.span()
                if any(not (end <= s or start >= e) for s, e in occupied):
                    continue
                occupied.append((start, end))
                matches.append((start, end, dish, m.group(0)))

        if not matches:
            return []

        matches.sort(key=lambda item: item[0])
        results: list[ParsedOrderItem] = []

        for idx, (start, end, dish, span_text) in enumerate(matches):
            prev_end = matches[idx - 1][1] if idx > 0 else 0
            next_start = matches[idx + 1][0] if idx + 1 < len(matches) else len(clause)
            prefix = clause[prev_end:start].strip()
            suffix = clause[end:next_start].strip()

            qty = self._extract_quantity(prefix)
            allowed = set(json.loads(dish.allowed_modifiers_json))
            modifiers = self._extract_modifiers(f"{prefix} {suffix}".strip(), allowed)

            assert dish.id is not None
            results.append(
                ParsedOrderItem(
                    menu_item_id=dish.id,
                    dish_name=dish.name,
                    quantity=qty,
                    modifiers=modifiers,
                    confidence=0.92,
                    matched_span=f"{prefix} {span_text} {suffix}".strip(),
                )
            )
        return results

    def _extract_quantity(self, prefix: str) -> int:
        digit_matches = re.findall(r"\b(\d{1,2})\b", prefix)
        if digit_matches:
            return max(1, min(20, int(digit_matches[-1])))
        for word in reversed(prefix.split()):
            if word in _NUMBER_WORDS:
                return _NUMBER_WORDS[word]
        return 1

    def _extract_modifiers(self, window: str, allowed: set[str]) -> list[str]:
        found: list[str] = []
        for phrase, canonical in sorted(
            _MODIFIER_ALIASES.items(), key=lambda pair: len(pair[0]), reverse=True
        ):
            if (
                re.search(rf"\b{re.escape(phrase)}\b", window)
                and (not allowed or canonical in allowed)
                and canonical not in found
            ):
                found.append(canonical)
        return found


def get_order_parser() -> OrderParserEngine:
    """Return active OrderParserEngine instance."""
    return StarterOrderParser()
