"""Campus circular / notice temporal & footfall impact extractor."""

from __future__ import annotations

import re
from datetime import date, timedelta

_DATE_RANGE_RE = re.compile(
    r"(\d{1,2})\s*[-–to]+\s*(\d{1,2})\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*",
    re.IGNORECASE,
)
_SINGLE_DATE_RE = re.compile(
    r"(\d{1,2})\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*",
    re.IGNORECASE,
)

_MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}

_DEPTS = ("CSE", "ECE", "EEE", "MECH", "CIVIL", "MBA", "MCA", "UG", "PG", "ALL")


def parse_campus_notice(
    raw_text: str,
    title: str = "Campus Circular",
    reference_date: date | None = None,
) -> dict[str, object]:
    """Extract event_type, date range, affected departments, and footfall multiplier."""
    text = raw_text.strip()
    lower = text.lower()
    today = reference_date or date.today()

    # 1. Event type & footfall multiplier
    event_type = "NORMAL"
    multiplier = 1.0
    confidence = 0.85

    if any(k in lower for k in ("holiday", "closed", "bandh", "vacation", "no classes")):
        event_type = "HOLIDAY"
        multiplier = 0.25
        confidence = 0.93
    elif any(k in lower for k in ("exam", "mid-sem", "midsem", "end-sem", "viva", "test")):
        event_type = "EXAM"
        multiplier = 0.65 if "afternoon" not in lower else 0.55
        confidence = 0.92
    elif any(
        k in lower
        for k in ("half day", "half-day", "rain", "suspended", "afternoon off", "early dispersal")
    ):
        event_type = "HALF_DAY"
        multiplier = 0.55
        confidence = 0.91
    elif any(
        k in lower for k in ("fest", "cultural", "hackathon", "symposium", "sports", "annual day")
    ):
        event_type = "FEST"
        multiplier = 1.35
        confidence = 0.90

    # 2. Date range extraction
    start_dt = today
    end_dt = today + timedelta(days=2)
    m_range = _DATE_RANGE_RE.search(text)
    if m_range:
        d1, d2, mon_str = int(m_range.group(1)), int(m_range.group(2)), m_range.group(3).lower()[:3]
        mon = _MONTHS.get(mon_str, today.month)
        try:
            start_dt = date(today.year, mon, min(28, max(1, d1)))
            end_dt = date(today.year, mon, min(28, max(1, d2)))
        except ValueError:
            pass
    else:
        m_single = _SINGLE_DATE_RE.search(text)
        if m_single:
            d1, mon_str = int(m_single.group(1)), m_single.group(2).lower()[:3]
            mon = _MONTHS.get(mon_str, today.month)
            try:
                start_dt = date(today.year, mon, min(28, max(1, d1)))
                end_dt = start_dt
            except ValueError:
                pass

    # 3. Affected departments
    found_depts = [d for d in _DEPTS if re.search(rf"\b{d}\b", text, re.IGNORECASE)]
    if not found_depts:
        found_depts = ["ALL_CAMPUS"]

    return {
        "title": title.strip() or f"{event_type.title()} Notice",
        "raw_text": text,
        "event_type": event_type,
        "start_date": start_dt.isoformat(),
        "end_date": end_dt.isoformat(),
        "affected_departments": found_depts,
        "footfall_multiplier": round(multiplier, 2),
        "confidence": round(confidence, 2),
    }
