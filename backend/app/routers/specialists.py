"""Public specialist catalogue. Only approved specialists are visible; contact details are never exposed."""

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import not_found
from app.core.utils import PageParams, escape_like, make_page, paginate
from app.db.session import get_db
from app.models import Review, Service, Specialist, User, specialist_categories
from app.schemas.common import Page
from app.schemas.consultations import ReviewOut
from app.schemas.specialists import CredentialPublic, SpecialistDetail, SpecialistSummary

router = APIRouter(prefix="/specialists", tags=["specialists"])

SortKey = Literal["rating", "experience", "consultations", "newest", "price_asc", "price_desc"]


def public_summary(sp: Specialist) -> SpecialistSummary:
    m = SpecialistSummary.model_validate(sp)
    m.services = [s for s in m.services if s.is_active]
    return m


def public_detail(sp: Specialist) -> SpecialistDetail:
    m = SpecialistDetail.model_validate(sp)
    m.services = [s for s in m.services if s.is_active]
    m.credentials = [CredentialPublic.model_validate(c) for c in sp.credentials if c.verification_status == "verified"]
    m.availability = [a for a in m.availability if a.is_available]
    return m


@router.get("", response_model=Page[SpecialistSummary])
def list_specialists(
    q: str | None = Query(default=None, max_length=100),
    category: str | None = None,
    region: str | None = None,
    is_online: bool | None = None,
    min_rating: float | None = Query(default=None, ge=0, le=5),
    min_price: int | None = Query(default=None, ge=0),
    max_price: int | None = Query(default=None, ge=0),
    sort: SortKey = "rating",
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
):
    stmt = select(Specialist).where(Specialist.verification_status == "approved")

    if q and q.strip():
        like = f"%{escape_like(q.strip().lower())}%"
        stmt = stmt.where(
            or_(
                func.lower(Specialist.full_name).like(like, escape="\\"),
                func.lower(func.coalesce(Specialist.university, "")).like(like, escape="\\"),
                func.lower(func.coalesce(Specialist.license_number, "")).like(like, escape="\\"),
                func.lower(func.coalesce(Specialist.bio, "")).like(like, escape="\\"),
            )
        )
    if category:
        stmt = stmt.where(
            exists().where(
                specialist_categories.c.specialist_id == Specialist.id,
                specialist_categories.c.category_id == category,
            )
        )
    if region:
        stmt = stmt.where(Specialist.region == region)
    if is_online is not None:
        stmt = stmt.where(Specialist.is_online == is_online)
    if min_rating is not None:
        stmt = stmt.where(Specialist.rating_avg >= min_rating)
    if min_price is not None or max_price is not None:
        price_filter = [Service.specialist_id == Specialist.id, Service.is_active.is_(True)]
        if min_price is not None:
            price_filter.append(Service.price >= min_price)
        if max_price is not None:
            price_filter.append(Service.price <= max_price)
        stmt = stmt.where(exists().where(*price_filter))

    if sort in ("price_asc", "price_desc"):
        cheapest = (
            select(Service.specialist_id.label("sid"), func.min(Service.price).label("p"))
            .where(Service.is_active.is_(True))
            .group_by(Service.specialist_id)
            .subquery()
        )
        stmt = stmt.outerjoin(cheapest, cheapest.c.sid == Specialist.id)
        order = cheapest.c.p.asc() if sort == "price_asc" else cheapest.c.p.desc()
        stmt = stmt.order_by(order.nulls_last(), Specialist.id)
    elif sort == "experience":
        stmt = stmt.order_by(Specialist.experience_years.desc(), Specialist.id)
    elif sort == "consultations":
        stmt = stmt.order_by(Specialist.consultation_count.desc(), Specialist.id)
    elif sort == "newest":
        stmt = stmt.order_by(Specialist.created_at.desc(), Specialist.id)
    else:
        stmt = stmt.order_by(Specialist.is_online.desc(), Specialist.rating_avg.desc(), Specialist.rating_count.desc(), Specialist.id)

    params = PageParams(page, page_size)
    rows, total = paginate(db, stmt, params)
    return make_page([public_summary(s) for s in rows], total, params)


def _approved_or_404(db: Session, specialist_id: str) -> Specialist:
    sp = db.scalar(
        select(Specialist)
        .where(Specialist.id == specialist_id, Specialist.verification_status == "approved")
        .options(selectinload(Specialist.credentials), selectinload(Specialist.availability))
    )
    if sp is None:
        raise not_found("Advokat topilmadi")
    return sp


@router.get("/{specialist_id}", response_model=SpecialistDetail)
def get_specialist(specialist_id: str, db: Session = Depends(get_db)):
    return public_detail(_approved_or_404(db, specialist_id))


@router.get("/{specialist_id}/reviews", response_model=Page[ReviewOut])
def specialist_reviews(specialist_id: str, page: int = 1, page_size: int = 20, db: Session = Depends(get_db)):
    _approved_or_404(db, specialist_id)
    stmt = (
        select(Review)
        .where(Review.specialist_id == specialist_id, Review.status == "active")
        .options(selectinload(Review.user).selectinload(User.profile))
        .order_by(Review.created_at.desc(), Review.id)
    )
    params = PageParams(page, page_size)
    rows, total = paginate(db, stmt, params)
    return make_page([ReviewOut.model_validate(r) for r in rows], total, params)
