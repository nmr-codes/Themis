"""Consultation lifecycle and escrow. All state changes happen here; routers only translate HTTP.

Callers own the transaction: these functions mutate and flush, the router commits.
"""

import uuid
from datetime import timedelta
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.errors import AppError, bad_request, conflict, forbidden, not_found
from app.core.utils import utcnow
from app.models import AIConversation, Consultation, Review, Service, Specialist, Transaction, User
from app.schemas.consultations import ConsultationCreate
from app.services.common import compute_fee, fits_working_hours, has_conflict, notify

Role = Literal["client", "specialist", "admin"]

CONSULTATION_LOAD = (
    selectinload(Consultation.user).selectinload(User.profile),
    selectinload(Consultation.specialist),
    selectinload(Consultation.service),
    selectinload(Consultation.transaction),
    selectinload(Consultation.review).selectinload(Review.user).selectinload(User.profile),
)


# ----------------------------------------------------------------- access
def load_for_actor(db: Session, user: User, consultation_id: str) -> tuple[Consultation, Role]:
    """Return the consultation and the actor's role in it. Non-participants get 404 (no existence leak)."""
    c = db.scalar(select(Consultation).where(Consultation.id == consultation_id).options(*CONSULTATION_LOAD))
    if c is None:
        raise not_found("Konsultatsiya topilmadi")
    if user.profile.role == "admin":
        return c, "admin"
    if c.user_id == user.id:
        return c, "client"
    if c.specialist.user_id == user.id:
        return c, "specialist"
    raise not_found("Konsultatsiya topilmadi")


def _require_role(actual: Role, *allowed: Role) -> None:
    if actual not in allowed:
        raise forbidden("Bu amalni bajarish uchun ruxsatingiz yo'q")


def _require_status(c: Consultation, *allowed: str) -> None:
    if c.status not in allowed:
        raise conflict(
            f"Konsultatsiya holati '{c.status}' bo'lganda bu amalni bajarib bo'lmaydi", "invalid_state"
        )


def _tx(c: Consultation) -> Transaction:
    if c.transaction is None:  # created together with the consultation; guard anyway
        raise AppError(500, "missing_transaction", "To'lov yozuvi topilmadi")
    return c.transaction


# ---------------------------------------------------------------- booking
def create_consultation(db: Session, user: User, data: ConsultationCreate) -> Consultation:
    s = get_settings()
    service = db.get(Service, data.service_id)
    if service is None:
        raise not_found("Xizmat topilmadi")
    if data.specialist_id and data.specialist_id != service.specialist_id:
        raise bad_request("Xizmat ko'rsatilgan advokatga tegishli emas", "service_mismatch")
    if not service.is_active:
        raise conflict("Bu xizmat hozir mavjud emas", "service_inactive")

    specialist = db.get(Specialist, service.specialist_id)
    if specialist is None or specialist.verification_status != "approved":
        raise conflict("Bu advokat hozir buyurtma qabul qilmaydi", "specialist_unavailable")
    if specialist.user_id == user.id:
        raise bad_request("O'zingizga konsultatsiya band qila olmaysiz", "self_booking")

    now = utcnow()
    start = data.scheduled_at
    if start < now + timedelta(minutes=s.booking_lead_minutes):
        raise bad_request(
            f"Konsultatsiya kamida {s.booking_lead_minutes} daqiqa keyingi vaqtga rejalashtirilishi kerak",
            "too_soon",
        )
    if start > now + timedelta(days=s.booking_horizon_days):
        raise bad_request(f"Konsultatsiyani {s.booking_horizon_days} kundan keyinga band qilib bo'lmaydi", "too_far")
    if not fits_working_hours(specialist.availability, start, service.duration_minutes):
        raise conflict("Tanlangan vaqt advokatning ish jadvaliga to'g'ri kelmaydi", "outside_working_hours")
    if has_conflict(db, specialist.id, start, service.duration_minutes):
        raise conflict("Bu vaqt band. Boshqa vaqtni tanlang", "slot_taken")

    if data.ai_conversation_id:
        conv = db.get(AIConversation, data.ai_conversation_id)
        if conv is None or conv.user_id != user.id:
            raise bad_request("AI suhbati topilmadi", "invalid_ai_conversation")

    c = Consultation(
        user_id=user.id,
        specialist_id=specialist.id,
        service_id=service.id,
        ai_conversation_id=data.ai_conversation_id,
        status="pending",
        scheduled_at=start,
        user_notes=data.user_notes,
    )
    fee, net = compute_fee(service.price, s.platform_commission_percent)
    c.transaction = Transaction(
        user_id=user.id,
        specialist_id=specialist.id,
        amount=service.price,
        platform_fee=fee,
        specialist_amount=net,
        currency=service.currency,
        status="pending",
    )
    db.add(c)
    db.flush()
    notify(
        db,
        specialist.user_id,
        "consultation_requested",
        "Yangi konsultatsiya so'rovi",
        f"{user.profile.full_name} sizdan '{service.name}' xizmatini so'radi",
        {"consultation_id": c.id},
    )
    return c


# -------------------------------------------------------------- transitions
def accept(db: Session, c: Consultation, role: Role) -> None:
    _require_role(role, "specialist")
    _require_status(c, "pending")
    c.status = "scheduled"
    if c.service.format in ("video", "audio"):
        c.meeting_link = f"https://meet.jit.si/themis-{c.id}"
    notify(
        db, c.user_id, "consultation_accepted", "So'rovingiz qabul qilindi",
        f"{c.specialist.full_name} konsultatsiyani tasdiqladi", {"consultation_id": c.id},
    )


def cancel(db: Session, c: Consultation, actor: User, role: Role, reason: str | None) -> None:
    """Covers client cancel, specialist reject/cancel and admin cancel."""
    _require_status(c, "pending", "accepted", "scheduled")
    if role in ("specialist", "admin") and not (reason or "").strip():
        raise bad_request("Bekor qilish sababini ko'rsating", "reason_required")
    now = utcnow()
    tx = _tx(c)
    if tx.status in ("held", "paid"):
        late_client = (
            role == "client"
            and c.scheduled_at is not None
            and (c.scheduled_at - now) < timedelta(hours=get_settings().cancel_free_hours)
        )
        tx.status = "refund_pending" if late_client else "refunded"
    c.status = "cancelled"
    c.cancelled_at = now
    c.cancelled_by = actor.id
    c.cancellation_reason = (reason or "").strip() or None

    other_user = c.specialist.user_id if role == "client" else c.user_id
    notify(
        db, other_user, "consultation_cancelled", "Konsultatsiya bekor qilindi",
        c.cancellation_reason, {"consultation_id": c.id, "refund_status": tx.status},
    )


def start(db: Session, c: Consultation, role: Role) -> None:
    _require_role(role, "client", "specialist")
    _require_status(c, "scheduled")
    tx = _tx(c)
    if tx.status != "held":
        raise AppError(402, "payment_required", "Boshlashdan oldin to'lov amalga oshirilishi kerak")
    now = utcnow()
    if c.scheduled_at and now < c.scheduled_at - timedelta(minutes=get_settings().start_window_minutes):
        raise conflict("Konsultatsiya vaqti hali kelmadi", "too_early")
    c.status = "in_progress"
    c.started_at = now
    other = c.specialist.user_id if role == "client" else c.user_id
    notify(db, other, "consultation_started", "Konsultatsiya boshlandi", None, {"consultation_id": c.id})


def complete(db: Session, c: Consultation, role: Role, specialist_notes: str | None) -> None:
    _require_role(role, "specialist")
    _require_status(c, "in_progress")
    tx = _tx(c)
    c.status = "completed"
    c.completed_at = utcnow()
    if specialist_notes is not None:
        c.specialist_notes = specialist_notes
    if tx.status == "held":
        tx.status = "completed"  # escrow released to the specialist
    c.specialist.consultation_count += 1
    notify(
        db, c.user_id, "consultation_completed", "Konsultatsiya yakunlandi",
        "Advokatni baholashni unutmang", {"consultation_id": c.id},
    )


def dispute(db: Session, c: Consultation, role: Role, reason: str) -> None:
    _require_role(role, "client")
    _require_status(c, "in_progress", "completed")
    if c.status == "completed" and c.completed_at is not None:
        if utcnow() - c.completed_at > timedelta(days=get_settings().dispute_window_days):
            raise conflict("Nizo qo'yish muddati tugagan", "dispute_window_closed")
    tx = _tx(c)
    c.status = "disputed"
    c.cancellation_reason = None
    if tx.status in ("held", "completed"):
        tx.status = "disputed"
    c.user_notes = ((c.user_notes + "\n\n") if c.user_notes else "") + f"[Nizo] {reason}"
    notify(
        db, c.specialist.user_id, "consultation_disputed", "Konsultatsiya bo'yicha nizo ochildi",
        None, {"consultation_id": c.id},
    )


def resolve_dispute(db: Session, c: Consultation, outcome: Literal["release", "refund"]) -> None:
    _require_status(c, "disputed")
    tx = _tx(c)
    now = utcnow()
    if outcome == "release":
        c.status = "completed"
        if c.completed_at is None:
            c.completed_at = now
            c.specialist.consultation_count += 1
        tx.status = "completed"
    else:
        if c.completed_at is not None:
            c.specialist.consultation_count = max(0, c.specialist.consultation_count - 1)
        c.status = "cancelled"
        c.cancelled_at = now
        tx.status = "refunded"
    for uid in (c.user_id, c.specialist.user_id):
        notify(db, uid, "dispute_resolved", "Nizo hal qilindi", f"Natija: {outcome}", {"consultation_id": c.id})


def pay(db: Session, c: Consultation, role: Role, provider: str) -> Transaction:
    _require_role(role, "client")
    if get_settings().payment_mode != "mock":
        raise AppError(501, "payments_not_configured", "To'lov shlyuzi sozlanmagan")
    _require_status(c, "pending", "scheduled")
    tx = _tx(c)
    if tx.status != "pending":
        raise conflict("Bu konsultatsiya uchun to'lov allaqachon amalga oshirilgan", "already_paid")
    tx.status = "held"  # funds are escrowed until the consultation completes
    tx.payment_provider = provider
    tx.payment_id = f"mock_{uuid.uuid4().hex[:16]}"
    notify(
        db, c.specialist.user_id, "payment_held", "To'lov eskrouga qo'yildi",
        None, {"consultation_id": c.id},
    )
    return tx


def refund_pending(db: Session, tx: Transaction) -> None:
    if tx.status != "refund_pending":
        raise conflict("Faqat 'refund_pending' holatidagi to'lovni qaytarish mumkin", "invalid_state")
    tx.status = "refunded"
    notify(db, tx.user_id, "refund_issued", "To'lov qaytarildi", None, {"consultation_id": tx.consultation_id})
