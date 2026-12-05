"""SQLModel table definitions matching ARCHITECTURE.md Section 3."""

from datetime import datetime

from sqlalchemy import DateTime
from sqlmodel import Field, Relationship, SQLModel


class MenuItem(SQLModel, table=True):
    """Curated canteen dish with prep complexity and Hinglish aliases."""

    __tablename__ = "menu_items"

    id: int | None = Field(default=None, primary_key=True)
    slug: str = Field(index=True, unique=True)
    name: str
    outlet: str = Field(default="canteen", index=True)
    category: str = Field(index=True)
    price_inr: int
    prep_minutes: int
    complexity_weight: int = Field(ge=1, le=5)
    aliases_json: str = Field(default="[]")
    allowed_modifiers_json: str = Field(default="[]")
    is_available: bool = Field(default=True)


class TimeSlot(SQLModel, table=True):
    """5-minute pickup window tracked by kitchen complexity points."""

    __tablename__ = "time_slots"

    slot_id: str = Field(primary_key=True)
    outlet: str = Field(default="canteen", index=True)
    start_time: datetime = Field(index=True, sa_type=DateTime(timezone=False))
    end_time: datetime = Field(sa_type=DateTime(timezone=False))
    max_capacity_points: int = Field(default=25)
    used_capacity_points: int = Field(default=0)
    status: str = Field(default="OPEN", index=True)  # OPEN | THROTTLED | CLOSED


class Order(SQLModel, table=True):
    """Student pre-order tied atomically to a single 5-minute pickup slot."""

    __tablename__ = "orders"

    id: int | None = Field(default=None, primary_key=True)
    order_code: str = Field(index=True, unique=True)
    student_id: str = Field(index=True)
    student_name: str
    raw_input_text: str = Field(default="")
    outlet: str = Field(default="canteen", index=True)
    slot_id: str = Field(foreign_key="time_slots.slot_id", index=True)
    custom_start_time: datetime | None = Field(
        default=None, sa_type=DateTime(timezone=False)
    )
    custom_end_time: datetime | None = Field(
        default=None, sa_type=DateTime(timezone=False)
    )
    total_price_inr: int
    total_complexity: int
    status: str = Field(
        default="CONFIRMED", index=True
    )  # CONFIRMED | PREPARING | READY | PICKED_UP | HOLD_EXPIRED
    qr_payload: str = Field(default="")
    qr_signature: str = Field(default="")
    created_at: datetime = Field(
        default_factory=datetime.now, sa_type=DateTime(timezone=False)
    )
    picked_up_at: datetime | None = Field(
        default=None, sa_type=DateTime(timezone=False)
    )

    items: list["OrderItem"] = Relationship(back_populates="order")


class OrderItem(SQLModel, table=True):
    """Line item belonging to an Order."""

    __tablename__ = "order_items"

    id: int | None = Field(default=None, primary_key=True)
    order_id: int = Field(foreign_key="orders.id", index=True)
    menu_item_id: int = Field(foreign_key="menu_items.id", index=True)
    quantity: int = Field(ge=1)
    modifiers_json: str = Field(default="[]")
    unit_price_inr: int
    complexity_subtotal: int

    order: Order | None = Relationship(back_populates="items")


class Review(SQLModel, table=True):
    """Post-meal student feedback and ABSA aspect polarity output."""

    __tablename__ = "reviews"

    id: int | None = Field(default=None, primary_key=True)
    order_id: int | None = Field(default=None, foreign_key="orders.id", index=True)
    menu_item_id: int = Field(foreign_key="menu_items.id", index=True)
    raw_text: str
    aspects_json: str = Field(default="[]")
    created_at: datetime = Field(
        default_factory=datetime.now, sa_type=DateTime(timezone=False)
    )


class CampusNotice(SQLModel, table=True):
    """Extracted event/schedule signal from unstructured campus circulars."""

    __tablename__ = "campus_notices"

    id: int | None = Field(default=None, primary_key=True)
    title: str
    raw_text: str
    event_type: str = Field(default="NORMAL")  # EXAM | HALF_DAY | FEST | HOLIDAY | NORMAL
    start_date: str
    end_date: str
    affected_departments: str = Field(default="[]")
    footfall_multiplier: float = Field(default=1.0)
    confidence: float = Field(default=0.9)
    created_at: datetime = Field(
        default_factory=datetime.now, sa_type=DateTime(timezone=False)
    )


class DailySummaryLog(SQLModel, table=True):
    """Historical daily sales, weather, ABSA quality, and waste metrics per dish."""

    __tablename__ = "daily_summary_logs"

    id: int | None = Field(default=None, primary_key=True)
    date: str = Field(index=True)
    menu_item_id: int = Field(foreign_key="menu_items.id", index=True)
    units_ordered: int
    units_prepared: int
    units_wasted: int
    weather_condition: str = Field(default="MILD")
    avg_absa_quality: float = Field(default=0.75)
    notice_multiplier: float = Field(default=1.0)


class UserAccount(SQLModel, table=True):
    """Prototype portal account for Student or Cafe (KDS / Manager) login."""

    __tablename__ = "user_accounts"

    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    display_name: str
    portal: str = Field(index=True)  # student | cafe
    staff_role: str = Field(default="student")  # student | kds | manager
    password_hash: str
    created_at: datetime = Field(
        default_factory=datetime.now, sa_type=DateTime(timezone=False)
    )
