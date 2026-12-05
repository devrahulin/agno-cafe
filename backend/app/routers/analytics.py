"""Phase 3 analytics, ABSA review, campus notice, forecast, and queue simulator endpoints."""

from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.db.database import get_session
from app.db.models import CampusNotice, MenuItem, Review
from app.nlp.absa import ASPECT_KEYS, analyze_review_aspects
from app.nlp.notice_extractor import parse_campus_notice
from app.services.forecaster import compute_forecast_ablation
from app.services.queue_sim import run_queue_simulation

router = APIRouter(prefix="/api", tags=["analytics"])


class ReviewCreate(BaseModel):
    """Student post-meal review input."""

    menu_item_id: int
    order_id: int | None = None
    raw_text: str = Field(min_length=2)


class NoticeParseRequest(BaseModel):
    """Unstructured campus circular text to extract and optionally persist."""

    title: str = "Campus Circular"
    raw_text: str = Field(min_length=4)
    save: bool = True


class QueueSimRequest(BaseModel):
    """Interactive queue simulator parameters."""

    surge_students: int = Field(default=120, ge=20, le=500)
    slot_capacity_points: int = Field(default=25, ge=10, le=60)


@router.post("/reviews", status_code=201)
def create_review(
    payload: ReviewCreate,
    session: Annotated[Session, Depends(get_session)],
) -> dict[str, object]:
    """Store a student review and return extracted 5-aspect ABSA polarities."""
    dish = session.get(MenuItem, payload.menu_item_id)
    aspects = analyze_review_aspects(payload.raw_text)
    review = Review(
        order_id=payload.order_id,
        menu_item_id=payload.menu_item_id,
        raw_text=payload.raw_text.strip(),
        aspects_json=json.dumps(aspects),
    )
    session.add(review)
    session.commit()
    session.refresh(review)
    return {
        "id": review.id,
        "menu_item_id": review.menu_item_id,
        "dish_name": dish.name if dish else f"Dish #{payload.menu_item_id}",
        "raw_text": review.raw_text,
        "aspects": aspects,
        "created_at": review.created_at.isoformat(),
    }


@router.get("/analytics/absa")
def get_absa_summary(
    session: Annotated[Session, Depends(get_session)],
    outlet: Annotated[str, Query()] = "canteen",
) -> dict[str, object]:
    """Aggregate 5-aspect ABSA scores and surface Dish Quality Alerts."""
    menu_items = session.exec(select(MenuItem).where(MenuItem.outlet == outlet)).all()
    dish_map = {m.id: m for m in menu_items if m.id is not None}

    reviews = session.exec(
        select(Review).order_by(Review.id.desc())  # type: ignore[union-attr]
    ).all()

    dish_stats: dict[int, dict[str, dict[str, int]]] = {}
    recent_reviews: list[dict[str, object]] = []

    for rev in reviews:
        dish = dish_map.get(rev.menu_item_id)
        if dish is None:
            continue
        aspects = json.loads(rev.aspects_json)
        if len(recent_reviews) < 8:
            recent_reviews.append(
                {
                    "id": rev.id,
                    "menu_item_id": rev.menu_item_id,
                    "dish_name": dish.name,
                    "raw_text": rev.raw_text,
                    "aspects": aspects,
                    "created_at": rev.created_at.isoformat(),
                }
            )
        bucket = dish_stats.setdefault(
            rev.menu_item_id,
            {k: {"positive": 0, "negative": 0, "neutral": 0} for k in ASPECT_KEYS},
        )
        for asp in aspects:
            key = asp.get("aspect")
            pol = asp.get("polarity")
            if key in bucket and pol in ("positive", "negative", "neutral"):
                bucket[key][pol] += 1

    alerts: list[dict[str, object]] = []
    dish_scores: list[dict[str, object]] = []
    for mid, counts in dish_stats.items():
        dish = dish_map[mid]
        neg_quality = counts["food_quality"]["negative"]
        neg_temp = counts["temperature"]["negative"]
        if neg_quality + neg_temp >= 2:
            alerts.append(
                {
                    "menu_item_id": mid,
                    "dish_name": dish.name,
                    "negative_count": neg_quality + neg_temp,
                    "message": (
                        f"{dish.name}: Temperature ({neg_temp} neg) & Food Quality "
                        f"({neg_quality} neg) spike — inspect batch holding & recipe."
                    ),
                }
            )
        dish_scores.append(
            {
                "menu_item_id": mid,
                "dish_name": dish.name,
                "aspects": counts,
            }
        )

    return {
        "outlet": outlet,
        "alerts": alerts,
        "dish_scores": dish_scores,
        "recent_reviews": recent_reviews,
    }


@router.get("/notices")
def list_notices(
    session: Annotated[Session, Depends(get_session)],
) -> list[dict[str, object]]:
    """Return recent extracted campus notices."""
    rows = session.exec(
        select(CampusNotice).order_by(CampusNotice.id.desc())  # type: ignore[union-attr]
    ).all()
    return [
        {
            "id": n.id,
            "title": n.title,
            "raw_text": n.raw_text,
            "event_type": n.event_type,
            "start_date": n.start_date,
            "end_date": n.end_date,
            "affected_departments": json.loads(n.affected_departments),
            "footfall_multiplier": n.footfall_multiplier,
            "confidence": n.confidence,
        }
        for n in rows[:10]
    ]


@router.post("/notices/parse")
def parse_and_save_notice(
    payload: NoticeParseRequest,
    session: Annotated[Session, Depends(get_session)],
) -> dict[str, object]:
    """Extract structured event & footfall impact from a campus circular."""
    extracted = parse_campus_notice(payload.raw_text, title=payload.title)
    if payload.save:
        notice = CampusNotice(
            title=str(extracted["title"]),
            raw_text=str(extracted["raw_text"]),
            event_type=str(extracted["event_type"]),
            start_date=str(extracted["start_date"]),
            end_date=str(extracted["end_date"]),
            affected_departments=json.dumps(extracted["affected_departments"]),
            footfall_multiplier=float(extracted["footfall_multiplier"]),  # type: ignore[arg-type]
            confidence=float(extracted["confidence"]),  # type: ignore[arg-type]
        )
        session.add(notice)
        session.commit()
        session.refresh(notice)
        extracted["id"] = notice.id
    return extracted


@router.get("/analytics/forecast")
def get_forecast_ablation(
    session: Annotated[Session, Depends(get_session)],
    outlet: Annotated[str, Query()] = "canteen",
) -> dict[str, object]:
    """Return Baseline vs. NLP-Augmented demand forecast & waste reduction metrics."""
    return compute_forecast_ablation(session, outlet=outlet)


@router.post("/analytics/simulate-queue")
def simulate_queue(payload: QueueSimRequest) -> dict[str, object]:
    """Run interactive FIFO vs. Agno 5-minute load-balanced queue simulation."""
    return run_queue_simulation(
        surge_students=payload.surge_students,
        slot_capacity_points=payload.slot_capacity_points,
    )
