"""Phase 2 fast_local Code-Mixed Hinglish + English Order Parser.

Supports:
- Hinglish & English number words ('ek', 'do', 'teen', 'double', ...) and unit tokens
- Clause-scoped modifiers preventing bleed across adjacent items
- Explicit, space-separated ASR, bare-hour ('1 baje', '2 pm'), and relative ('abhi', '15 min baad') slots
- Longest-span exact alias matching + fuzzy typo recovery with calibrated confidence
- Residual unparsed token surfacing for unrecognized dishes
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime, timedelta
from difflib import SequenceMatcher

from app.config import get_settings, normalize_canteen_dt
from app.db.models import MenuItem
from app.nlp.interfaces import OrderParserEngine
from app.schemas.nlp import ParsedOrderItem, ParseOrderResponse

_COLON_SLOT_RE = re.compile(
    r"\b(?:at|for|by)?\s*(?P<hour>\d{1,2})\s*[:.]\s*(?P<minute>\d{2})\s*(?P<ampm>am|pm)?(?:\s*(?:slot|baje|pm|am))?\b",
    re.IGNORECASE,
)

_SPACE_SLOT_RE = re.compile(
    r"\b(?:(?:at|for|slot)\s+)?(?P<hour>1[0-2]|0?[1-9])\s+(?P<minute>[0-5]\d)\s*(?P<ampm>am|pm|baje|slot)\b",
    re.IGNORECASE,
)

_HOUR_ONLY_SLOT_RE = re.compile(
    r"\b(?:at|for)?\s*(?P<hour>1[0-2]|0?[1-9])\s*(?P<marker>am|pm|baje)(?:\s*slot)?\b",
    re.IGNORECASE,
)

_REL_MINUTES_RE = re.compile(
    r"\b(?:(?:in|after)\s+(?P<mins_pre>\d{1,2})\s*(?:min|mins|minute|minutes|m)\b|(?P<mins_post>\d{1,2})\s*(?:min|mins|minute|minutes|m)\s*(?:baad|later|mein|me))\b",
    re.IGNORECASE,
)

_IMMEDIATE_SLOT_RE = re.compile(
    r"\b(?:abhi|turant|asap|right now|immediately)\b",
    re.IGNORECASE,
)

_MODIFIER_ALIASES: dict[str, str] = {
    "kurkura": "crispy",
    "karara": "crispy",
    "crispy": "crispy",
    "thoda kam sugar": "less_sugar",
    "kam sugar": "less_sugar",
    "kam cheeni": "less_sugar",
    "kam chini": "less_sugar",
    "kam meetha": "less_sugar",
    "less sugar": "less_sugar",
    "low sugar": "less_sugar",
    "sugar free": "no_sugar",
    "zero sugar": "no_sugar",
    "bina sugar": "no_sugar",
    "bina cheeni": "no_sugar",
    "no sugar": "no_sugar",
    "without sugar": "no_sugar",
    "less oil": "less_oil",
    "kam oil": "less_oil",
    "kam tel": "less_oil",
    "low oil": "less_oil",
    "no oil": "less_oil",
    "extra spicy": "spicy",
    "zyada spicy": "spicy",
    "zyada teekha": "spicy",
    "teekha": "spicy",
    "tikha": "spicy",
    "spicy": "spicy",
    "kam teekha": "less_spicy",
    "less spicy": "less_spicy",
    "no spicy": "less_spicy",
    "bina mirchi": "less_spicy",
    "mild": "less_spicy",
    "bina pyaaz": "no_onion",
    "bina pyaz": "no_onion",
    "without onion": "no_onion",
    "no onion": "no_onion",
    "pack karo": "parcel",
    "takeaway": "parcel",
    "take away": "parcel",
    "parcel": "parcel",
    "pack": "parcel",
    "half plate": "half",
    "aadha": "half",
    "half": "half",
    "extra cheese": "extra_cheese",
    "double cheese": "extra_cheese",
    "cheese": "extra_cheese",
    "extra butter": "extra_butter",
    "makhan": "extra_butter",
    "extra gravy": "extra_gravy",
    "extra sambar": "extra_sambhar",
    "extra sambhar": "extra_sambhar",
    "extra chutney": "extra_chutney",
    "no chutney": "no_chutney",
    "bina chutney": "no_chutney",
    "extra mayo": "extra_mayo",
    "mayo": "extra_mayo",
    "extra ginger": "extra_ginger",
    "adrak": "extra_ginger",
    "extra strong": "extra_strong",
    "kadak": "extra_strong",
    "less ice": "less_ice",
    "kam ice": "less_ice",
    "no ice": "less_ice",
    "bina baraf": "less_ice",
    "less rice": "less_rice",
    "kam rice": "less_rice",
    "dry": "dry",
    "gravy": "gravy",
    "egg": "egg",
    "chicken": "chicken",
    "tea": "tea",
    "coffee": "coffee",
    "chocolate": "chocolate",
    "vanilla": "vanilla",
    "mango": "mango",
}

_NUMBER_WORDS: dict[str, int] = {
    "ek": 1,
    "ik": 1,
    "one": 1,
    "single": 1,
    "a": 1,
    "an": 1,
    "do": 2,
    "doo": 2,
    "two": 2,
    "double": 2,
    "teen": 3,
    "three": 3,
    "char": 4,
    "chaar": 4,
    "four": 4,
    "paanch": 5,
    "panch": 5,
    "five": 5,
    "chhe": 6,
    "che": 6,
    "six": 6,
    "saat": 7,
    "seven": 7,
    "aath": 8,
    "eight": 8,
    "nau": 9,
    "nine": 9,
    "das": 10,
    "ten": 10,
}

_STOP_WORDS = {
    "slot",
    "baje",
    "please",
    "pls",
    "plz",
    "bhai",
    "bhaiya",
    "anna",
    "sir",
    "madam",
    "karo",
    "kardo",
    "dena",
    "dedo",
    "de",
    "chahiye",
    "lagao",
    "laga",
    "order",
    "bhej",
    "plate",
    "plates",
    "pc",
    "pcs",
    "piece",
    "pieces",
    "cup",
    "cups",
    "glass",
    "glasses",
    "with",
    "me",
    "mein",
    "for",
    "at",
    "ko",
    "ke",
    "ka",
    "ki",
    "pe",
    "par",
    "ekdam",
    "thoda",
    "zyada",
    "extra",
    "kam",
    "less",
    "no",
    "bina",
}


def _round_slot_up(dt: datetime) -> str:
    """Round a datetime up to the next 5-minute slot HH:MM string."""
    rem = dt.minute % 5
    delta = (5 - rem) if rem else 0
    rounded = (dt + timedelta(minutes=delta)).replace(second=0, microsecond=0)
    return rounded.strftime("%H:%M")


def _normalize_hour(hour: int, marker: str) -> int:
    m = marker.lower()
    if m == "pm" and hour < 12:
        return hour + 12
    if m in ("", "baje", "slot") and 1 <= hour <= 6:
        return hour + 12
    return hour


def _fuzzy_similarity(a: str, b: str) -> float:
    """Blend SequenceMatcher ratio with consonant-skeleton ratio for Hinglish typos."""
    base = SequenceMatcher(None, a, b).ratio()
    skel_a = re.sub(r"[aeiouh]", "", a)
    skel_b = re.sub(r"[aeiouh]", "", b)
    if len(skel_a) >= 2 and len(skel_b) >= 2:
        skel = SequenceMatcher(None, skel_a, skel_b).ratio()
        return 0.72 * base + 0.28 * skel
    return base


class FastLocalOrderParser:
    """Fast CPU-friendly code-mixed Hinglish + English order parser (<150ms)."""

    engine_mode: str = "fast_local"

    def parse(
        self,
        text: str,
        menu_items: list[MenuItem],
        reference_time: datetime | None = None,
    ) -> ParseOrderResponse:
        """Extract dishes, quantities, modifiers, pickup slot, and confidence."""
        t0 = time.perf_counter()
        settings = get_settings()
        ref = normalize_canteen_dt(reference_time) or settings.default_reference_time()

        normalized = re.sub(r"\s+", " ", text.strip().lower())
        requested_slot, working = self._extract_requested_slot(normalized, ref)

        # Build alias list longest-first so multi-word aliases win over single tokens.
        alias_entries: list[tuple[str, MenuItem]] = []
        for dish in menu_items:
            if not dish.is_available:
                continue
            aliases = json.loads(dish.aliases_json)
            aliases.append(dish.name.lower())
            for alias in set(aliases):
                alias_clean = re.sub(r"\s+", " ", alias.lower().strip())
                if alias_clean:
                    alias_entries.append((alias_clean, dish))
        alias_entries.sort(key=lambda pair: len(pair[0]), reverse=True)

        clauses = [
            c.strip()
            for c in re.split(r"[,;+&]|\band\b|\baur\b|\bn\b", working)
            if c.strip()
        ]
        parsed_items: list[ParsedOrderItem] = []
        unparsed_tokens: list[str] = []

        for clause in clauses:
            items_in_clause, residual = self._parse_clause(clause, alias_entries)
            parsed_items.extend(items_in_clause)
            unparsed_tokens.extend(residual)

        if parsed_items and not unparsed_tokens:
            overall_conf = round(
                sum(i.confidence for i in parsed_items) / len(parsed_items), 2
            )
        elif parsed_items:
            overall_conf = round(
                min(0.68, sum(i.confidence for i in parsed_items) / len(parsed_items)),
                2,
            )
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

    def _extract_requested_slot(
        self, text: str, ref: datetime
    ) -> tuple[str | None, str]:
        """Extract HH:MM or relative pickup window and strip slot tokens from text."""
        for regex in (_COLON_SLOT_RE, _SPACE_SLOT_RE):
            m = regex.search(text)
            if m:
                hour = _normalize_hour(int(m.group("hour")), m.group("ampm") or "")
                minute = (int(m.group("minute")) // 5) * 5
                slot = f"{hour:02d}:{minute:02d}" if 0 <= hour <= 23 and 0 <= minute <= 55 else None
                cleaned = re.sub(r"\s+", " ", f"{text[:m.start()]} {text[m.end():]}").strip()
                return slot, cleaned

        m_hour = _HOUR_ONLY_SLOT_RE.search(text)
        if m_hour:
            hour = _normalize_hour(int(m_hour.group("hour")), m_hour.group("marker"))
            slot = f"{hour:02d}:00" if 0 <= hour <= 23 else None
            cleaned = re.sub(
                r"\s+", " ", f"{text[:m_hour.start()]} {text[m_hour.end():]}"
            ).strip()
            return slot, cleaned

        m_rel = _REL_MINUTES_RE.search(text)
        if m_rel:
            mins_raw = m_rel.group("mins_pre") or m_rel.group("mins_post")
            mins = max(1, min(180, int(mins_raw)))
            slot = _round_slot_up(ref + timedelta(minutes=mins))
            cleaned = re.sub(
                r"\s+", " ", f"{text[:m_rel.start()]} {text[m_rel.end():]}"
            ).strip()
            return slot, cleaned

        m_now = _IMMEDIATE_SLOT_RE.search(text)
        if m_now:
            slot = _round_slot_up(ref + timedelta(minutes=5))
            cleaned = re.sub(
                r"\s+", " ", f"{text[:m_now.start()]} {text[m_now.end():]}"
            ).strip()
            return slot, cleaned

        return None, text

    def _parse_clause(
        self,
        clause: str,
        alias_entries: list[tuple[str, MenuItem]],
    ) -> tuple[list[ParsedOrderItem], list[str]]:
        """Match dishes via 4-tier priority: multi-exact -> multi-fuzzy -> single-exact -> single-fuzzy."""
        # Each match: (start, end, dish, matched_text, confidence)
        matches: list[tuple[int, int, MenuItem, str, float]] = []
        occupied: list[tuple[int, int]] = []

        multi_word_aliases = [(a, d) for a, d in alias_entries if len(a.split()) >= 2]
        single_word_aliases = [(a, d) for a, d in alias_entries if len(a.split()) == 1]

        def _claim_exact(entries: list[tuple[str, MenuItem]], conf: float) -> None:
            for alias, dish in entries:
                pattern = re.compile(rf"\b{re.escape(alias)}\b")
                for m in pattern.finditer(clause):
                    start, end = m.span()
                    if any(not (end <= s or start >= e) for s, e in occupied):
                        continue
                    occupied.append((start, end))
                    matches.append((start, end, dish, m.group(0), conf))

        # Tier 1: Multi-word exact aliases (e.g., "masala dosa", "chicken roll")
        _claim_exact(multi_word_aliases, 0.95)

        # Tier 2: Multi-word fuzzy typo matches on leftover spans (e.g., "masla dosa" -> "masala dosa")
        tier2_hits, _ = self._match_fuzzy_and_residuals(
            clause, occupied, alias_entries, gram_sizes=(3, 2), min_score=0.82
        )
        for hit in tier2_hits:
            start, end = hit[0], hit[1]
            if not any(not (end <= s or start >= e) for s, e in occupied):
                occupied.append((start, end))
                matches.append(hit)

        # Tier 3: Single-word exact aliases (e.g., "chai", "dosa", "maggi")
        _claim_exact(single_word_aliases, 0.92)

        # Tier 4: Single-word fuzzy typo matches + residual unknown tokens
        tier4_hits, residual_tokens = self._match_fuzzy_and_residuals(
            clause, occupied, alias_entries, gram_sizes=(1,), min_score=0.78
        )
        matches.extend(tier4_hits)

        if not matches:
            return [], residual_tokens

        matches.sort(key=lambda item: item[0])
        results: list[ParsedOrderItem] = []

        for idx, (start, end, dish, span_text, conf) in enumerate(matches):
            raw_prev_gap = clause[matches[idx - 1][1] : start] if idx > 0 else clause[:start]
            raw_next_gap = (
                clause[end : matches[idx + 1][0]]
                if idx + 1 < len(matches)
                else clause[end:]
            )

            prefix = self._tail_for_current_item(raw_prev_gap) if idx > 0 else raw_prev_gap.strip()
            suffix = (
                self._head_for_current_item(raw_next_gap)
                if idx + 1 < len(matches)
                else raw_next_gap.strip()
            )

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
                    confidence=conf,
                    matched_span=re.sub(r"\s+", " ", f"{prefix} {span_text} {suffix}").strip(),
                )
            )
        return results, residual_tokens

    def _match_fuzzy_and_residuals(
        self,
        clause: str,
        occupied: list[tuple[int, int]],
        alias_entries: list[tuple[str, MenuItem]],
        gram_sizes: tuple[int, ...] = (3, 2, 1),
        min_score: float = 0.78,
    ) -> tuple[list[tuple[int, int, MenuItem, str, float]], list[str]]:
        """Scan unmatched spans for typo matches and collect true residual unknowns."""
        occupied_sorted = sorted(occupied)
        gaps: list[tuple[int, int]] = []
        cursor = 0
        for s, e in occupied_sorted:
            if cursor < s:
                gaps.append((cursor, s))
            cursor = max(cursor, e)
        if cursor < len(clause):
            gaps.append((cursor, len(clause)))

        fuzzy_hits: list[tuple[int, int, MenuItem, str, float]] = []
        residuals: list[str] = []

        for g_start, g_end in gaps:
            gap_text = clause[g_start:g_end]
            # Strip known modifier phrases from the gap before checking dish typos / unknowns
            cleaned_gap = self._strip_modifiers_and_fillers(gap_text)
            if not cleaned_gap:
                continue

            token_matches = list(re.finditer(r"[a-z]+", cleaned_gap))
            if not token_matches:
                continue

            used_tok_idxs: set[int] = set()
            for n in gram_sizes:
                for i in range(len(token_matches) - n + 1):
                    if any(idx in used_tok_idxs for idx in range(i, i + n)):
                        continue
                    toks = [token_matches[j].group(0) for j in range(i, i + n)]
                    phrase = " ".join(toks)
                    if len(phrase) < 4:
                        continue
                    best_dish: MenuItem | None = None
                    best_score = 0.0
                    for alias, dish in alias_entries:
                        if abs(len(alias.split()) - n) > 1:
                            continue
                        score = _fuzzy_similarity(phrase, alias)
                        if score > best_score:
                            best_score = score
                            best_dish = dish
                    if best_dish is not None and best_score >= min_score:
                        first_pos = clause.find(toks[0], g_start, g_end)
                        last_pos = clause.find(
                            toks[-1], first_pos if first_pos != -1 else g_start, g_end
                        )
                        abs_start = first_pos if first_pos != -1 else g_start
                        abs_end = (
                            last_pos + len(toks[-1])
                            if last_pos != -1
                            else min(g_end, abs_start + len(phrase))
                        )
                        conf = round(min(0.84, max(0.72, best_score * 0.92)), 2)
                        fuzzy_hits.append(
                            (abs_start, abs_end, best_dish, phrase, conf)
                        )
                        used_tok_idxs.update(range(i, i + n))

            leftover = [
                token_matches[i].group(0)
                for i in range(len(token_matches))
                if i not in used_tok_idxs
            ]
            if leftover:
                residuals.append(" ".join(leftover))

        return fuzzy_hits, residuals

    def _strip_modifiers_and_fillers(self, text: str) -> str:
        working = text
        for phrase in sorted(_MODIFIER_ALIASES.keys(), key=len, reverse=True):
            working = re.sub(rf"\b{re.escape(phrase)}\b", " ", working)
        tokens: list[str] = []
        for tok in re.findall(r"[a-z0-9]+", working):
            if tok.isdigit() or tok in _NUMBER_WORDS or tok in _STOP_WORDS:
                continue
            tokens.append(tok)
        return " ".join(tokens)

    def _tail_for_current_item(self, gap: str) -> str:
        """Keep the quantity prefix segment after previous dish's trailing modifiers."""
        tokens = gap.strip().split()
        for idx, tok in enumerate(tokens):
            clean = re.sub(r"[^a-z0-9]", "", tok)
            if clean.isdigit() or clean in _NUMBER_WORDS:
                return " ".join(tokens[idx:])
        return ""

    def _head_for_current_item(self, gap: str) -> str:
        """Keep trailing modifiers before the next item's quantity starts."""
        tokens = gap.strip().split()
        for idx, tok in enumerate(tokens):
            clean = re.sub(r"[^a-z0-9]", "", tok)
            if clean.isdigit() or clean in _NUMBER_WORDS:
                return " ".join(tokens[:idx])
        return gap.strip()

    def _extract_quantity(self, prefix: str) -> int:
        digit_matches = re.findall(r"\b(\d{1,2})\b", prefix)
        if digit_matches:
            return max(1, min(20, int(digit_matches[-1])))
        for word in reversed(re.findall(r"[a-z]+", prefix)):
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


StarterOrderParser = FastLocalOrderParser


def get_order_parser() -> OrderParserEngine:
    """Return active OrderParserEngine instance."""
    return FastLocalOrderParser()
