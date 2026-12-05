"""Phase 3 tests: 5-aspect ABSA, Campus Notice Extractor, Forecast Ablation, and Queue Simulator."""

from __future__ import annotations

from app.nlp.absa import analyze_review_aspects
from app.nlp.notice_extractor import parse_campus_notice
from app.services.queue_sim import run_queue_simulation


def test_absa_extracts_hinglish_mixed_polarities() -> None:
    """Hinglish review 'dosa thanda tha aur sambhar watery, par delivery fast' splits polarities."""
    aspects = analyze_review_aspects(
        "dosa thanda tha aur sambhar watery, par delivery fast"
    )
    by_aspect = {a["aspect"]: a["polarity"] for a in aspects}
    assert by_aspect["temperature"] == "negative"
    assert by_aspect["food_quality"] == "negative"
    assert by_aspect["wait_time"] == "positive"


def test_notice_extractor_parses_exam_and_fest() -> None:
    """Exam circular lowers footfall multiplier; fest raises it."""
    exam = parse_campus_notice(
        "Mid-sem exams 14-18 Nov for CSE and UG; afternoon lectures suspended."
    )
    assert exam["event_type"] == "EXAM"
    assert exam["footfall_multiplier"] == 0.55
    assert "CSE" in exam["affected_departments"]  # type: ignore[operator]

    fest = parse_campus_notice(
        "Annual Tech Fest 24-26 Nov; all UG and PG departments participating."
    )
    assert fest["event_type"] == "FEST"
    assert fest["footfall_multiplier"] == 1.35


def test_queue_simulation_reduces_wait_time() -> None:
    """Agno 5-minute load balancing reduces peak queue and average wait time vs. FIFO."""
    sim = run_queue_simulation(surge_students=140, slot_capacity_points=25)
    assert sim["avg_wait_agno_min"] < sim["avg_wait_fifo_min"]  # type: ignore[operator]
    assert sim["peak_queue_agno"] < sim["peak_queue_fifo"]  # type: ignore[operator]
    assert sim["wait_reduction_pct"] > 20.0  # type: ignore[operator]


def test_phase3_analytics_endpoints_end_to_end(client) -> None:
    """Seeded ABSA alerts, review submission, notice parse, forecast, and queue sim APIs work."""
    absa_res = client.get("/api/analytics/absa?outlet=canteen")
    assert absa_res.status_code == 200
    absa_data = absa_res.json()
    assert len(absa_data["alerts"]) >= 1
    assert absa_data["alerts"][0]["dish_name"] == "Masala Dosa"

    menu = client.get("/api/menu?outlet=canteen").json()
    chai = next(m for m in menu if m["slug"] == "tea-coffee")
    rev_res = client.post(
        "/api/reviews",
        json={"menu_item_id": chai["id"], "raw_text": "chai garam aur mast, fast pickup"},
    )
    assert rev_res.status_code == 201
    assert any(a["polarity"] == "positive" for a in rev_res.json()["aspects"])

    notice_res = client.post(
        "/api/notices/parse",
        json={
            "title": "Rain Half-Day",
            "raw_text": "Heavy rain alert 20 Nov; afternoon classes suspended.",
            "save": True,
        },
    )
    assert notice_res.status_code == 200
    assert notice_res.json()["event_type"] == "HALF_DAY"

    fc_res = client.get("/api/analytics/forecast?outlet=canteen")
    assert fc_res.status_code == 200
    fc = fc_res.json()
    assert fc["nlp_mae"] < fc["baseline_mae"]
    assert fc["waste_reduction_pct"] > 0

    sim_res = client.post(
        "/api/analytics/simulate-queue",
        json={"surge_students": 150, "slot_capacity_points": 25},
    )
    assert sim_res.status_code == 200
    assert sim_res.json()["wait_reduction_pct"] > 20.0
