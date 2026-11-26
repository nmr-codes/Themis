"""Consultations: booking, lifecycle actions, payment, notes, review."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_roles
from app.core.errors import bad_request, conflict, forbidden
from app.core.utils import PageParams, make_page, paginate
from app.db.session import get_db
from app.models import Consultation, Review, Specialist, User
from app.schemas.common import Page
from app.schemas.consultations import (
    CompleteIn,
    ConsultationCreate,
    ConsultationOut,
    NotesIn,
    PayIn,
    ReasonIn,
    RequiredReasonIn,
    ReviewCreate,
    ReviewOut,
    TransactionOut,
)
from app.services import consultations as svc
from app.services.common import notify, recompute_rating

router = APIRouter(prefix="/consultations", tags=["consultations"])


def _out(c: Consultation) -> ConsultationOut:
    return ConsultationOut.model_validate(c)


@router.post("", response_model=ConsultationOut, status_code=201)
def book(body: ConsultationCreate, user: User = Depends(require_roles("user")), db: Session = Depends(get_db)):
    c = svc.create_consultation(db, user, body)
    db.commit()
    c, _ = svc.load_for_actor(db, user, c.id)
    return _out(c)


@router.get("", response_model=Page[ConsultationOut])
def list_consultations(
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Consultation).options(*svc.CONSULTATION_LOAD)
    role = user.profile.role
    if role == "specialist":
        stmt = stmt.where(Consultation.specialist_id.in_(select(Specialist.id).where(Specialist.user_id == user.id)))
    elif role == "user":
        stmt = stmt.where(Consultation.user_id == user.id)
    if status:
        statuses = [s.strip() for s in status.split(",") if s.strip()]
        stmt = stmt.where(Consultation.status.in_(statuses))
    stmt = stmt.order_by(Consultation.scheduled_at.desc(), Consultation.created_at.desc(), Consultation.id)
    params = PageParams(page, page_size)
    rows, total = paginate(db, stmt, params)
    return make_page([_out(c) for c in rows], total, params)


@router.get("/{consultation_id}", response_model=ConsultationOut)
def get_consultation(consultation_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c, _ = svc.load_for_actor(db, user, consultation_id)
    return _out(c)


def _act(db: Session, user: User, consultation_id: str):
    c, role = svc.load_for_actor(db, user, consultation_id)
    return c, role


@router.post("/{consultation_id}/accept", response_model=ConsultationOut)
def accept(consultation_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c, role = _act(db, user, consultation_id)
    svc.accept(db, c, role)
    db.commit()
    return _out(c)


@router.post("/{consultation_id}/reject", response_model=ConsultationOut)
def reject(consultation_id: str, body: RequiredReasonIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c, role = _act(db, user, consultation_id)
    if role != "specialist":
        raise forbidden("Faqat advokat so'rovni rad eta oladi")
    if c.status != "pending":
        raise conflict("Faqat kutilayotgan so'rovni rad etish mumkin", "invalid_state")
    svc.cancel(db, c, user, role, body.reason)
    db.commit()
    return _out(c)


@router.post("/{consultation_id}/cancel", response_model=ConsultationOut)
def cancel(consultation_id: str, body: ReasonIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c, role = _act(db, user, consultation_id)
    svc.cancel(db, c, user, role, body.reason)
    db.commit()
    return _out(c)


@router.post("/{consultation_id}/pay", response_model=TransactionOut)
def pay(consultation_id: str, body: PayIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c, role = _act(db, user, consultation_id)
    tx = svc.pay(db, c, role, body.provider)
    db.commit()
    return tx


@router.post("/{consultation_id}/start", response_model=ConsultationOut)
def start(consultation_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c, role = _act(db, user, consultation_id)
    svc.start(db, c, role)
    db.commit()
    return _out(c)


@router.post("/{consultation_id}/complete", response_model=ConsultationOut)
def complete(consultation_id: str, body: CompleteIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c, role = _act(db, user, consultation_id)
    svc.complete(db, c, role, body.specialist_notes)
    db.commit()
    return _out(c)


@router.post("/{consultation_id}/dispute", response_model=ConsultationOut)
def dispute(consultation_id: str, body: RequiredReasonIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c, role = _act(db, user, consultation_id)
    svc.dispute(db, c, role, body.reason)
    db.commit()
    return _out(c)


@router.patch("/{consultation_id}/notes", response_model=ConsultationOut)
def update_notes(consultation_id: str, body: NotesIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Clients edit their own notes; specialists edit theirs. Closed consultations are read-only."""
    c, role = _act(db, user, consultation_id)
    if role == "admin":
        raise forbidden()
    if c.status in ("cancelled", "disputed"):
        raise conflict("Bu konsultatsiyani tahrirlab bo'lmaydi", "invalid_state")
    if role == "client":
        c.user_notes = body.notes
    else:
        c.specialist_notes = body.notes
    db.commit()
    return _out(c)


@router.post("/{consultation_id}/review", response_model=ReviewOut, status_code=201)
def create_review(consultation_id: str, body: ReviewCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c, role = _act(db, user, consultation_id)
    if role != "client":
        raise forbidden("Faqat mijoz baho qoldira oladi")
    if c.status != "completed":
        raise conflict("Baho faqat yakunlangan konsultatsiyaga qoldiriladi", "invalid_state")
    if c.review is not None:
        raise conflict("Bu konsultatsiya allaqachon baholangan", "already_reviewed")
    if body.rating < 1:  # defensive; the schema already enforces 1..5
        raise bad_request("Noto'g'ri baho")
    review = Review(
        consultation_id=c.id,
        user_id=user.id,
        specialist_id=c.specialist_id,
        rating=body.rating,
        comment=(body.comment or "").strip() or None,
    )
    db.add(review)
    recompute_rating(db, c.specialist_id)
    notify(
        db, c.specialist.user_id, "review_received", "Yangi baho",
        f"{body.rating}/5", {"consultation_id": c.id},
    )
    db.commit()
    db.refresh(review)
    return ReviewOut.model_validate(review)
