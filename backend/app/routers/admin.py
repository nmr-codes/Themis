"""Admin console: stats, users, specialist verification, disputes, money, moderation, audit log.

Every mutating action writes an audit_logs row.
"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.deps import request_ip, require_admin
from app.core.errors import bad_request, conflict, not_found
from app.core.utils import PageParams, escape_like, make_page, paginate
from app.db.session import get_db
from app.models import (
    AuditLog,
    Complaint,
    Consultation,
    Profile,
    Review,
    Specialist,
    SpecialistCredential,
    Transaction,
    User,
)
from app.schemas.common import Page
from app.schemas.consultations import ConsultationOut, ReviewOut, TransactionOut
from app.schemas.misc import (
    AdminUserOut,
    AdminUserUpdate,
    AuditLogOut,
    ComplaintAdminUpdate,
    ComplaintOut,
    CredentialDecisionIn,
    DisputeResolveIn,
    ReviewModerationIn,
    VerificationDecisionIn,
)
from app.schemas.specialists import CredentialOut, SpecialistSelf
from app.services import consultations as svc
from app.services.common import audit, notify, recompute_rating

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])

# decision -> (allowed current states, resulting state)
VERIFICATION_TRANSITIONS = {
    "approve": (("pending",), "approved"),
    "reject": (("pending",), "rejected"),
    "request_revision": (("pending",), "revision_needed"),
    "suspend": (("approved",), "suspended"),
    "reinstate": (("suspended",), "approved"),
}


def _count(db: Session, model, *conditions) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*conditions)) or 0


def _sum(db: Session, column, *conditions) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(column), 0)).where(*conditions)) or 0)


def _group(db: Session, column) -> dict[str, int]:
    return {k: v for k, v in db.execute(select(column, func.count()).group_by(column)).all()}


# ------------------------------------------------------------------- stats
@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    return {
        "users_by_role": _group(db, Profile.role),
        "specialists_by_status": _group(db, Specialist.verification_status),
        "consultations_by_status": _group(db, Consultation.status),
        "transactions_by_status": _group(db, Transaction.status),
        "money": {
            "currency": "UZS",
            "commission_percent": get_settings().platform_commission_percent,
            "gross_released": _sum(db, Transaction.amount, Transaction.status == "completed"),
            "platform_revenue": _sum(db, Transaction.platform_fee, Transaction.status == "completed"),
            "specialist_payouts": _sum(db, Transaction.specialist_amount, Transaction.status == "completed"),
            "in_escrow": _sum(db, Transaction.amount, Transaction.status.in_(("held", "disputed"))),
            "pending_refunds": _sum(db, Transaction.amount, Transaction.status == "refund_pending"),
        },
        "queues": {
            "pending_verifications": _count(db, Specialist, Specialist.verification_status == "pending"),
            "pending_credentials": _count(db, SpecialistCredential, SpecialistCredential.verification_status == "pending"),
            "open_complaints": _count(db, Complaint, Complaint.status.in_(("open", "investigating"))),
            "disputed_consultations": _count(db, Consultation, Consultation.status == "disputed"),
            "flagged_reviews": _count(db, Review, Review.status == "flagged"),
        },
    }


# ------------------------------------------------------------------- users
def _user_out(u: User) -> AdminUserOut:
    p = u.profile
    return AdminUserOut(
        id=u.id, email=u.email, is_active=u.is_active, full_name=p.full_name, phone=p.phone,
        region=p.region, role=p.role, created_at=u.created_at,
    )


@router.get("/users", response_model=Page[AdminUserOut])
def list_users(
    q: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
):
    stmt = select(User).join(Profile, Profile.user_id == User.id).options(selectinload(User.profile))
    if q and q.strip():
        like = f"%{escape_like(q.strip().lower())}%"
        stmt = stmt.where(
            or_(func.lower(User.email).like(like, escape="\\"), func.lower(Profile.full_name).like(like, escape="\\"))
        )
    if role:
        stmt = stmt.where(Profile.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)
    stmt = stmt.order_by(User.created_at.desc(), User.id)
    params = PageParams(page, page_size)
    rows, total = paginate(db, stmt, params)
    return make_page([_user_out(u) for u in rows], total, params)


@router.patch("/users/{user_id}", response_model=AdminUserOut)
def update_user(
    user_id: str,
    body: AdminUserUpdate,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.scalar(select(User).where(User.id == user_id).options(selectinload(User.profile)))
    if user is None:
        raise not_found("Foydalanuvchi topilmadi")
    if user.id == admin.id:
        raise bad_request("O'z hisobingizning rolini yoki holatini o'zgartira olmaysiz", "self_modification")

    details = {}
    if body.role is not None and body.role != user.profile.role:
        if body.role == "specialist" and user.specialist is None:
            raise conflict("Advokat profili mavjud emas: foydalanuvchi advokat sifatida ro'yxatdan o'tishi kerak", "no_specialist_profile")
        details["role"] = [user.profile.role, body.role]
        user.profile.role = body.role
    if body.is_active is not None and body.is_active != user.is_active:
        details["is_active"] = [user.is_active, body.is_active]
        user.is_active = body.is_active
    if details:
        audit(db, admin, "user.update", "user", user.id, details, request_ip(request))
    db.commit()
    return _user_out(user)


# --------------------------------------------------------------- specialists
@router.get("/specialists", response_model=Page[SpecialistSelf])
def list_specialists(status: str | None = None, q: str | None = None, page: int = 1, page_size: int = 20, db: Session = Depends(get_db)):
    stmt = select(Specialist).options(selectinload(Specialist.credentials))
    if status:
        stmt = stmt.where(Specialist.verification_status == status)
    if q and q.strip():
        like = f"%{escape_like(q.strip().lower())}%"
        stmt = stmt.where(
            or_(
                func.lower(Specialist.full_name).like(like, escape="\\"),
                func.lower(func.coalesce(Specialist.license_number, "")).like(like, escape="\\"),
            )
        )
    stmt = stmt.order_by(Specialist.updated_at.desc(), Specialist.id)
    params = PageParams(page, page_size)
    rows, total = paginate(db, stmt, params)
    return make_page([SpecialistSelf.model_validate(s) for s in rows], total, params)


def _specialist(db: Session, specialist_id: str) -> Specialist:
    sp = db.scalar(select(Specialist).where(Specialist.id == specialist_id).options(selectinload(Specialist.credentials)))
    if sp is None:
        raise not_found("Advokat topilmadi")
    return sp


@router.get("/specialists/{specialist_id}", response_model=SpecialistSelf)
def get_specialist(specialist_id: str, db: Session = Depends(get_db)):
    return _specialist(db, specialist_id)


@router.post("/specialists/{specialist_id}/decision", response_model=SpecialistSelf)
def decide_verification(
    specialist_id: str,
    body: VerificationDecisionIn,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    sp = _specialist(db, specialist_id)
    allowed_from, result = VERIFICATION_TRANSITIONS[body.decision]
    if sp.verification_status not in allowed_from:
        raise conflict(
            f"'{body.decision}' amali '{sp.verification_status}' holatida mumkin emas", "invalid_state"
        )
    if body.decision == "approve":
        if not any(c.credential_type == "license" and c.verification_status == "verified" for c in sp.credentials):
            raise conflict("Tasdiqlashdan oldin kamida bitta litsenziya hujjati tasdiqlangan bo'lishi kerak", "license_not_verified")

    previous = sp.verification_status
    sp.verification_status = result
    sp.admin_notes = (body.notes or "").strip() or None
    if result != "approved":
        sp.is_online = False
    audit(db, admin, f"specialist.{body.decision}", "specialist", sp.id, {"from": previous, "to": result}, request_ip(request))
    notify(
        db, sp.user_id, "verification_" + result, "Profil holati yangilandi",
        sp.admin_notes, {"specialist_id": sp.id, "status": result},
    )
    db.commit()
    db.refresh(sp)
    return sp


@router.patch("/credentials/{credential_id}", response_model=CredentialOut)
def decide_credential(
    credential_id: str,
    body: CredentialDecisionIn,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    cred = db.get(SpecialistCredential, credential_id)
    if cred is None:
        raise not_found("Hujjat topilmadi")
    cred.verification_status = body.verification_status
    cred.admin_notes = (body.admin_notes or "").strip() or None
    audit(db, admin, "credential.review", "credential", cred.id, {"status": cred.verification_status}, request_ip(request))
    notify(
        db, cred.specialist.user_id, "credential_" + cred.verification_status, "Hujjat holati yangilandi",
        cred.title, {"credential_id": cred.id},
    )
    db.commit()
    return cred


# ------------------------------------------------------------- consultations
@router.get("/consultations", response_model=Page[ConsultationOut])
def list_consultations(status: str | None = None, page: int = 1, page_size: int = 20, db: Session = Depends(get_db)):
    stmt = select(Consultation).options(*svc.CONSULTATION_LOAD)
    if status:
        stmt = stmt.where(Consultation.status.in_([s.strip() for s in status.split(",") if s.strip()]))
    stmt = stmt.order_by(Consultation.created_at.desc(), Consultation.id)
    params = PageParams(page, page_size)
    rows, total = paginate(db, stmt, params)
    return make_page([ConsultationOut.model_validate(c) for c in rows], total, params)


@router.post("/consultations/{consultation_id}/resolve", response_model=ConsultationOut)
def resolve_dispute(
    consultation_id: str,
    body: DisputeResolveIn,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    c, _ = svc.load_for_actor(db, admin, consultation_id)
    svc.resolve_dispute(db, c, body.outcome)
    audit(db, admin, "dispute.resolve", "consultation", c.id, {"outcome": body.outcome, "notes": body.notes}, request_ip(request))
    db.commit()
    return ConsultationOut.model_validate(c)


# -------------------------------------------------------------- transactions
@router.get("/transactions", response_model=Page[TransactionOut])
def list_transactions(status: str | None = None, page: int = 1, page_size: int = 20, db: Session = Depends(get_db)):
    stmt = select(Transaction).order_by(Transaction.created_at.desc(), Transaction.id)
    if status:
        stmt = stmt.where(Transaction.status == status)
    params = PageParams(page, page_size)
    rows, total = paginate(db, stmt, params)
    return make_page([TransactionOut.model_validate(t) for t in rows], total, params)


@router.post("/transactions/{transaction_id}/refund", response_model=TransactionOut)
def refund_transaction(
    transaction_id: str, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)
):
    tx = db.get(Transaction, transaction_id)
    if tx is None:
        raise not_found("To'lov topilmadi")
    svc.refund_pending(db, tx)
    audit(db, admin, "transaction.refund", "transaction", tx.id, {"amount": tx.amount}, request_ip(request))
    db.commit()
    return tx


# ------------------------------------------------------------------- reviews
@router.get("/reviews", response_model=Page[ReviewOut])
def list_reviews(status: str | None = None, page: int = 1, page_size: int = 20, db: Session = Depends(get_db)):
    stmt = select(Review).order_by(Review.created_at.desc(), Review.id)
    if status:
        stmt = stmt.where(Review.status == status)
    params = PageParams(page, page_size)
    rows, total = paginate(db, stmt, params)
    return make_page([ReviewOut.model_validate(r) for r in rows], total, params)


@router.patch("/reviews/{review_id}", response_model=ReviewOut)
def moderate_review(
    review_id: str,
    body: ReviewModerationIn,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    review = db.get(Review, review_id)
    if review is None:
        raise not_found("Sharh topilmadi")
    previous = review.status
    review.status = body.status
    recompute_rating(db, review.specialist_id)
    audit(db, admin, "review.moderate", "review", review.id, {"from": previous, "to": body.status}, request_ip(request))
    db.commit()
    db.refresh(review)
    return ReviewOut.model_validate(review)


# ---------------------------------------------------------------- complaints
@router.get("/complaints", response_model=Page[ComplaintOut])
def list_complaints(status: str | None = None, page: int = 1, page_size: int = 20, db: Session = Depends(get_db)):
    stmt = select(Complaint).order_by(Complaint.created_at.desc(), Complaint.id)
    if status:
        stmt = stmt.where(Complaint.status == status)
    params = PageParams(page, page_size)
    rows, total = paginate(db, stmt, params)
    return make_page([ComplaintOut.model_validate(c) for c in rows], total, params)


@router.patch("/complaints/{complaint_id}", response_model=ComplaintOut)
def update_complaint(
    complaint_id: str,
    body: ComplaintAdminUpdate,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    complaint = db.get(Complaint, complaint_id)
    if complaint is None:
        raise not_found("Shikoyat topilmadi")
    changes = body.model_dump(exclude_unset=True)
    for key, value in changes.items():
        if value is not None:
            setattr(complaint, key, value)
    audit(db, admin, "complaint.update", "complaint", complaint.id, changes, request_ip(request))
    if complaint.status in ("resolved", "dismissed"):
        notify(db, complaint.reporter_id, "complaint_" + complaint.status, "Shikoyatingiz ko'rib chiqildi", complaint.admin_notes, {"complaint_id": complaint.id})
    db.commit()
    return complaint


# ----------------------------------------------------------------- audit log
@router.get("/audit-logs", response_model=Page[AuditLogOut])
def audit_logs(action: str | None = None, page: int = 1, page_size: int = 50, db: Session = Depends(get_db)):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    params = PageParams(page, page_size)
    rows, total = paginate(db, stmt, params)
    return make_page([AuditLogOut.model_validate(a) for a in rows], total, params)
