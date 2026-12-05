"""5-aspect Hinglish + English Aspect-Based Sentiment Analysis (ABSA) engine."""

from __future__ import annotations

import re
from dataclasses import dataclass

ASPECT_KEYS = (
    "food_quality",
    "temperature",
    "portion_size",
    "price",
    "wait_time",
)

_ASPECT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "food_quality": (
        "taste",
        "tasty",
        "quality",
        "fresh",
        "crispy",
        "soggy",
        "watery",
        "stale",
        "burnt",
        "oily",
        "bland",
        "masala",
        "sambhar",
        "chutney",
        "swad",
        "kharab",
        "bekar",
        "badhiya",
        "mast",
        "bakwas",
        "good",
        "bad",
        "yummy",
        "delicious",
    ),
    "temperature": (
        "hot",
        "warm",
        "cold",
        "cool",
        "garam",
        "thanda",
        "thandi",
        "lukewarm",
        "freezing",
        "steaming",
    ),
    "portion_size": (
        "portion",
        "quantity",
        "size",
        "filling",
        "small",
        "tiny",
        "huge",
        "kam",
        "zyada",
        "bhar",
        "pet",
        "less",
        "enough",
    ),
    "price": (
        "price",
        "cost",
        "expensive",
        "cheap",
        "worth",
        "value",
        "mehnga",
        "mehenga",
        "sasta",
        "overpriced",
        "paisa",
        "rupees",
    ),
    "wait_time": (
        "wait",
        "waiting",
        "queue",
        "line",
        "delay",
        "delayed",
        "late",
        "slow",
        "fast",
        "quick",
        "instant",
        "jaldi",
        "der",
        "time",
        "delivery",
        "pickup",
    ),
}

_POSITIVE_CUES = {
    "good",
    "great",
    "tasty",
    "fresh",
    "crispy",
    "hot",
    "warm",
    "garam",
    "steaming",
    "fast",
    "quick",
    "instant",
    "jaldi",
    "badhiya",
    "mast",
    "yummy",
    "delicious",
    "worth",
    "cheap",
    "sasta",
    "filling",
    "enough",
    "smooth",
    "awesome",
    "best",
    "nice",
}

_NEGATIVE_CUES = {
    "bad",
    "cold",
    "thanda",
    "thandi",
    "lukewarm",
    "watery",
    "soggy",
    "stale",
    "burnt",
    "oily",
    "bland",
    "kharab",
    "bekar",
    "bakwas",
    "slow",
    "late",
    "delay",
    "delayed",
    "der",
    "expensive",
    "mehnga",
    "mehenga",
    "overpriced",
    "small",
    "tiny",
    "kam",
    "less",
    "long",
}

_NEGATIONS = {"not", "no", "nahi", "na", "never", "bina"}
_CLAUSE_SPLIT_RE = re.compile(r"[,;.]|\b(?:aur|and|but|par|lekin|however)\b", re.IGNORECASE)
_WORD_RE = re.compile(r"[a-zA-Z0-9']+")


@dataclass(frozen=True)
class AspectSentiment:
    """Extracted sentiment for a single operational aspect."""

    aspect: str
    polarity: str  # positive | neutral | negative
    confidence: float
    matched_terms: list[str]


def analyze_review_aspects(text: str) -> list[dict[str, object]]:
    """Extract 5-aspect sentiment polarities from a Hinglish/English review."""
    clauses = [c.strip() for c in _CLAUSE_SPLIT_RE.split(text.lower()) if c.strip()]
    if not clauses:
        return []

    aspect_scores: dict[str, list[tuple[int, str]]] = {}

    for clause in clauses:
        tokens = _WORD_RE.findall(clause)
        if not tokens:
            continue

        clause_aspects: set[str] = set()
        for aspect, keywords in _ASPECT_KEYWORDS.items():
            for kw in keywords:
                if kw in tokens or (len(kw) > 4 and kw in clause):
                    clause_aspects.add(aspect)

        if not clause_aspects:
            continue

        score = 0
        matched: list[str] = []
        for idx, tok in enumerate(tokens):
            negated = idx > 0 and tokens[idx - 1] in _NEGATIONS
            if tok in _POSITIVE_CUES:
                score += -1 if negated else 1
                matched.append(tok)
            elif tok in _NEGATIVE_CUES:
                score += 1 if negated else -1
                matched.append(tok)

        for aspect in clause_aspects:
            aspect_scores.setdefault(aspect, []).append((score, ", ".join(matched)))

    results: list[dict[str, object]] = []
    for aspect in ASPECT_KEYS:
        entries = aspect_scores.get(aspect)
        if not entries:
            continue
        total_score = sum(s for s, _ in entries)
        terms = [t for _, t in entries if t]
        if total_score > 0:
            polarity = "positive"
            conf = min(0.96, 0.78 + 0.06 * total_score)
        elif total_score < 0:
            polarity = "negative"
            conf = min(0.96, 0.78 + 0.06 * abs(total_score))
        else:
            polarity = "neutral"
            conf = 0.72
        results.append(
            {
                "aspect": aspect,
                "polarity": polarity,
                "confidence": round(conf, 2),
                "matched_terms": terms,
            }
        )

    return results
