"""Reviews (specialist side), notifications and complaints."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.deps import get_current_specialist, get_current_user
from app.core.errors import bad_request, conflict, not_found
from app.core.utils import PageParams, make_page, paginate
from app.db.session import get_db
from app.models import Complaint, Consultation, Notification, Review, Specialist, User
from app.schemas.common import Message, Page
from app.schemas.consultations import ReviewOut, ReviewReplyIn
from app.schemas.misc import ComplaintCreate, ComplaintOut, NotificationOut
from app.services.common import notify

router = APIRouter(tags=["engagement"])


# ------------------------------------------------------------------ reviews
@router.get("/reviews/received", response_model=Page[ReviewOut])
def received_reviews(
    page: int = 1,
    page_size: int = 20,
    sp: Specialist = Depends(get_current_specialist),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Review)
        .where(Review.specialist_id == sp.id, Review.status != "removed")
        .options(selectinload(Review.user).selectinload(User.profile))
        .order_by(Review.created_at.desc(), Review.id)
    )
    params = PageParams(page, page_size)
    rows, total = paginate(db, stmt, params)
    return make_page([ReviewOut.model_validate(r) for r in rows], total, params)


@router.post("/reviews/{review_id}/reply", response_model=ReviewOut)
def reply_to_review(
    review_id: str,
    body: ReviewReplyIn,
    sp: Specialist = Depends(get_current_specialist),
    db: Session = Depends(get_db),
):
    review = db.get(Review, review_id)
    if review is None or review.specialist_id != sp.id or review.status == "removed":
        raise not_found("Sharh topilmadi")
    if review.specialist_reply:
        raise conflict("Bu sharhga allaqachon javob berilgan", "already_replied")
    review.specialist_reply = body.reply
    notify(db, review.user_id, "review_reply", "Advokat sharhingizga javob berdi", None, {"review_id": review.id})
    db.commit()
    db.refresh(review)
    return ReviewOut.model_validate(review)


# ------------------------------------------------------------ notifications
@router.get("/notifications", response_model=Page[NotificationOut])
def list_notifications(
    unread_only: bool = False,
    page: int = 1,
    page_size: int = 20,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    stmt = stmt.order_by(Notification.created_at.desc(), Notification.id)
    params = PageParams(page, page_size)
    rows, total = paginate(db, stmt, params)
    return make_page([NotificationOut.model_validate(n) for n in rows], total, params)


@router.get("/notifications/unread-count")
def unread_count(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    count = db.scalar(
        select(func.count(Notification.id)).where(Notification.user_id == user.id, Notification.is_read.is_(False))
    )
    return {"unread": count or 0}


@router.post("/notifications/read-all", response_model=Message)
def read_all(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.execute(
        update(Notification).where(Notification.user_id == user.id, Notification.is_read.is_(False)).values(is_read=True)
    )
    db.commit()
    return Message(message="Barcha bildirishnomalar o'qilgan deb belgilandi")


@router.post("/notifications/{notification_id}/read", response_model=NotificationOut)
def read_one(notification_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    n = db.get(Notification, notification_id)
    if n is None or n.user_id != user.id:
        raise not_found("Bildirishnoma topilmadi")
    n.is_read = True
    db.commit()
    return n


# --------------------------------------------------------------- complaints
@router.post("/complaints", response_model=ComplaintOut, status_code=201)
def create_complaint(body: ComplaintCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.type == "consultation" and not body.consultation_id:
        raise bad_request("consultation_id kerak", "missing_reference")
    if body.type == "review" and not body.review_id:
        raise bad_request("review_id kerak", "missing_reference")
    if body.type in ("specialist", "user") and not body.reported_user_id:
        raise bad_request("reported_user_id kerak", "missing_reference")

    if body.consultation_id:
        c = db.get(Consultation, body.consultation_id)
        if c is None or user.id not in (c.user_id, c.specialist.user_id):
            raise not_found("Konsultatsiya topilmadi")
    if body.review_id and db.get(Review, body.review_id) is None:
        raise not_found("Sharh topilmadi")
    if body.reported_user_id:
        if body.reported_user_id == user.id:
            raise bad_request("O'zingizdan shikoyat qila olmaysiz", "self_report")
        if db.get(User, body.reported_user_id) is None:
            raise not_found("Foydalanuvchi topilmadi")

    complaint = Complaint(reporter_id=user.id, **body.model_dump())
    db.add(complaint)
    db.commit()
    return complaint


@router.get("/complaints", response_model=Page[ComplaintOut])
def my_complaints(page: int = 1, page_size: int = 20, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Complaint).where(Complaint.reporter_id == user.id).order_by(Complaint.created_at.desc(), Complaint.id)
    params = PageParams(page, page_size)
    rows, total = paginate(db, stmt, params)
    return make_page([ComplaintOut.model_validate(c) for c in rows], total, params)
