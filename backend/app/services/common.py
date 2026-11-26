"""Small shared service helpers: fees, notifications, audit log, ratings, availability."""

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.utils import TASHKENT
from app.models import (
    Availability,
    AuditLog,
    Consultation,
    Notification,
    Review,
    Specialist,
    User,
)

BLOCKING_STATUSES = ("pending", "accepted", "scheduled", "in_progress")


def compute_fee(amount: int, percent: int) -> tuple[int, int]:
    """Return (platform_fee, specialist_amount). Whole UZS, half-up rounding, never loses a sum."""
    fee = (amount * percent + 50) // 100
    return fee, amount - fee


def notify(
    db: Session,
    user_id: str,
    type_: str,
    title: str,
    message: str | None = None,
    data: dict[str, Any] | None = None,
) -> None:
    db.add(Notification(user_id=user_id, type=type_, title=title, message=message, data=data or {}))


def audit(
    db: Session,
    actor: User | None,
    action: str,
    entity_type: str | None = None,
    entity_id: str | None = None,
    details: dict[str, Any] | None = None,
    ip: str | None = None,
) -> None:
    db.add(
        AuditLog(
            user_id=actor.id if actor else None,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details or {},
            ip_address=ip,
        )
    )


def recompute_rating(db: Session, specialist_id: str) -> None:
    """Mirror of the SQL trigger on_review_change: average over active reviews only."""
    db.flush()
    avg, count = db.execute(
        select(func.coalesce(func.avg(Review.rating), 0), func.count(Review.id)).where(
            Review.specialist_id == specialist_id, Review.status == "active"
        )
    ).one()
    specialist = db.get(Specialist, specialist_id)
    if specialist is not None:
        specialist.rating_avg = round(float(avg), 2)
        specialist.rating_count = int(count)


def local_dow(dt: datetime) -> int:
    """0 = Sunday ... 6 = Saturday, in Tashkent local time."""
    return (dt.astimezone(TASHKENT).weekday() + 1) % 7


def fits_working_hours(slots: list[Availability], start: datetime, duration_minutes: int) -> bool:
    """True if the whole session fits inside one available slot (or no schedule is defined)."""
    if not slots:
        return True
    local_start = start.astimezone(TASHKENT)
    local_end = local_start + timedelta(minutes=duration_minutes)
    if local_end.date() != local_start.date():
        return False
    dow = local_dow(start)
    for s in slots:
        if s.is_available and s.day_of_week == dow and s.start_time <= local_start.time() and local_end.time() <= s.end_time:
            return True
    return False


def has_conflict(db: Session, specialist_id: str, start: datetime, duration_minutes: int, exclude_id: str | None = None) -> bool:
    """True if another live consultation overlaps [start, start + duration)."""
    end = start + timedelta(minutes=duration_minutes)
    window_lo, window_hi = start - timedelta(hours=9), end
    stmt = select(Consultation).where(
        Consultation.specialist_id == specialist_id,
        Consultation.status.in_(BLOCKING_STATUSES),
        Consultation.scheduled_at.is_not(None),
        Consultation.scheduled_at >= window_lo,
        Consultation.scheduled_at < window_hi,
    )
    for other in db.scalars(stmt):
        if exclude_id and other.id == exclude_id:
            continue
        other_end = other.scheduled_at + timedelta(minutes=other.service.duration_minutes)
        if other.scheduled_at < end and start < other_end:
            return True
    return False
