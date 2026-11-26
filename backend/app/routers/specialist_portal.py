"""Specialist (advocate) portal: own profile, onboarding, services, credentials, schedule, earnings."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_specialist
from app.core.errors import bad_request, conflict, not_found
from app.core.config import get_settings
from app.core.utils import PageParams, make_page, paginate
from app.db.session import get_db
from app.models import (
    Availability,
    Consultation,
    LegalCategory,
    Profile,
    Service,
    Specialist,
    SpecialistCredential,
    Transaction,
)
from app.routers.reference import region_ids
from app.schemas.common import Page
from app.schemas.consultations import TransactionOut
from app.schemas.specialists import (
    AvailabilityOut,
    AvailabilityReplaceIn,
    CategoriesIn,
    CredentialIn,
    CredentialOut,
    CredentialUpdate,
    DashboardOut,
    EarningsOut,
    OnlineIn,
    ServiceIn,
    ServiceOut,
    ServiceUpdate,
    SpecialistSelf,
    SpecialistUpdate,
)
from app.services.common import notify

router = APIRouter(prefix="/specialist", tags=["specialist portal"])

EDITABLE_VERIFICATION_STATES = ("draft", "revision_needed", "rejected")


def _self(db: Session, sp: Specialist) -> SpecialistSelf:
    db.refresh(sp)
    return SpecialistSelf.model_validate(sp)


# ------------------------------------------------------------------ profile
@router.get("/profile", response_model=SpecialistSelf)
def get_profile(sp: Specialist = Depends(get_current_specialist), db: Session = Depends(get_db)):
    return _self(db, sp)


@router.patch("/profile", response_model=SpecialistSelf)
def update_profile(body: SpecialistUpdate, sp: Specialist = Depends(get_current_specialist), db: Session = Depends(get_db)):
    changes = body.model_dump(exclude_unset=True)
    for required in ("full_name", "phone"):
        if required in changes and changes[required] is None:
            raise bad_request(f"{required} bo'sh bo'lishi mumkin emas")
    if changes.get("region") and changes["region"] not in region_ids():
        raise bad_request("Noma'lum hudud", "invalid_region")

    locked = {"license_number", "chamber_name"} & changes.keys()
    if locked and sp.verification_status not in EDITABLE_VERIFICATION_STATES:
        raise conflict(
            "Litsenziya ma'lumotlari tasdiqlangandan keyin o'zgartirilmaydi. Administrator bilan bog'laning",
            "profile_locked",
        )
    new_license = changes.get("license_number")
    if new_license and new_license != sp.license_number:
        if db.scalar(select(Specialist.id).where(Specialist.license_number == new_license, Specialist.id != sp.id)):
            raise conflict("Bu litsenziya raqami allaqachon ro'yxatdan o'tgan", "license_taken")

    if "previous_workplaces" in changes and changes["previous_workplaces"] is not None:
        changes["previous_workplaces"] = [w.model_dump() for w in body.previous_workplaces or []]
    for key, value in changes.items():
        setattr(sp, key, value)

    shared = {k: changes[k] for k in ("full_name", "phone", "region", "avatar_url") if changes.get(k) is not None}
    if shared:
        profile = db.scalar(select(Profile).where(Profile.user_id == sp.user_id))
        for key, value in shared.items():
            setattr(profile, key, value)
    db.commit()
    return _self(db, sp)


@router.put("/categories", response_model=SpecialistSelf)
def set_categories(body: CategoriesIn, sp: Specialist = Depends(get_current_specialist), db: Session = Depends(get_db)):
    ids = list(dict.fromkeys(body.category_ids))
    found = list(db.scalars(select(LegalCategory).where(LegalCategory.id.in_(ids))))
    if len(found) != len(ids):
        raise bad_request("Noma'lum huquqiy soha ko'rsatilgan", "invalid_category")
    sp.categories = found
    db.commit()
    return _self(db, sp)


@router.post("/submit", response_model=SpecialistSelf)
def submit_for_verification(sp: Specialist = Depends(get_current_specialist), db: Session = Depends(get_db)):
    if sp.verification_status not in EDITABLE_VERIFICATION_STATES:
        raise conflict("Profil allaqachon yuborilgan yoki tasdiqlangan", "invalid_state")
    missing = []
    if not (sp.bio or "").strip():
        missing.append("bio")
    if not sp.region:
        missing.append("region")
    if not sp.categories:
        missing.append("categories")
    if not sp.license_number:
        missing.append("license_number")
    if not any(c.credential_type == "license" for c in sp.credentials):
        missing.append("license_credential")
    if not any(s.is_active for s in sp.services):
        missing.append("active_service")
    if missing:
        raise bad_request(f"Profil to'liq emas: {', '.join(missing)}", "incomplete_profile")

    sp.verification_status = "pending"
    sp.admin_notes = None
    for admin_id in db.scalars(select(Profile.user_id).where(Profile.role == "admin")):
        notify(db, admin_id, "specialist_submitted", "Yangi advokat arizasi", sp.full_name, {"specialist_id": sp.id})
    db.commit()
    return _self(db, sp)


@router.patch("/online", response_model=SpecialistSelf)
def set_online(body: OnlineIn, sp: Specialist = Depends(get_current_specialist), db: Session = Depends(get_db)):
    if sp.verification_status != "approved":
        raise conflict("Onlayn holatga faqat tasdiqlangan advokat o'ta oladi", "not_approved")
    sp.is_online = body.is_online
    db.commit()
    return _self(db, sp)


# -------------------------------------------------------------- credentials
@router.get("/credentials", response_model=list[CredentialOut])
def list_credentials(sp: Specialist = Depends(get_current_specialist)):
    return sp.credentials


@router.post("/credentials", response_model=CredentialOut, status_code=201)
def add_credential(body: CredentialIn, sp: Specialist = Depends(get_current_specialist), db: Session = Depends(get_db)):
    cred = SpecialistCredential(specialist_id=sp.id, **body.model_dump())
    db.add(cred)
    db.commit()
    return cred


def _own_credential(db: Session, sp: Specialist, credential_id: str) -> SpecialistCredential:
    cred = db.get(SpecialistCredential, credential_id)
    if cred is None or cred.specialist_id != sp.id:
        raise not_found("Hujjat topilmadi")
    return cred


@router.patch("/credentials/{credential_id}", response_model=CredentialOut)
def update_credential(
    credential_id: str, body: CredentialUpdate, sp: Specialist = Depends(get_current_specialist), db: Session = Depends(get_db)
):
    cred = _own_credential(db, sp, credential_id)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(cred, key, value)
    if cred.issue_date and cred.expiry_date and cred.expiry_date < cred.issue_date:
        raise bad_request("expiry_date issue_date dan oldin bo'lishi mumkin emas")
    cred.verification_status = "pending"  # any edit needs re-verification
    cred.admin_notes = None
    db.commit()
    return cred


@router.delete("/credentials/{credential_id}", status_code=204)
def delete_credential(credential_id: str, sp: Specialist = Depends(get_current_specialist), db: Session = Depends(get_db)):
    cred = _own_credential(db, sp, credential_id)
    if sp.verification_status == "approved" and cred.credential_type == "license" and cred.verification_status == "verified":
        raise conflict("Tasdiqlangan litsenziya hujjatini o'chirib bo'lmaydi", "credential_locked")
    db.delete(cred)
    db.commit()


# ----------------------------------------------------------------- services
@router.get("/services", response_model=list[ServiceOut])
def list_services(sp: Specialist = Depends(get_current_specialist)):
    return sp.services


@router.post("/services", response_model=ServiceOut, status_code=201)
def create_service(body: ServiceIn, sp: Specialist = Depends(get_current_specialist), db: Session = Depends(get_db)):
    svc = Service(specialist_id=sp.id, **body.model_dump())
    db.add(svc)
    db.commit()
    return svc


def _own_service(db: Session, sp: Specialist, service_id: str) -> Service:
    svc = db.get(Service, service_id)
    if svc is None or svc.specialist_id != sp.id:
        raise not_found("Xizmat topilmadi")
    return svc


@router.patch("/services/{service_id}", response_model=ServiceOut)
def update_service(
    service_id: str, body: ServiceUpdate, sp: Specialist = Depends(get_current_specialist), db: Session = Depends(get_db)
):
    svc = _own_service(db, sp, service_id)
    changes = body.model_dump(exclude_unset=True)
    for required in ("name", "duration_minutes", "price", "format", "is_active"):
        if required in changes and changes[required] is None:
            raise bad_request(f"{required} bo'sh bo'lishi mumkin emas")
    for key, value in changes.items():
        setattr(svc, key, value)
    db.commit()
    return svc


@router.delete("/services/{service_id}")
def delete_service(service_id: str, sp: Specialist = Depends(get_current_specialist), db: Session = Depends(get_db)):
    """Hard-delete when never booked; otherwise deactivate so consultation history stays intact."""
    svc = _own_service(db, sp, service_id)
    used = db.scalar(select(func.count(Consultation.id)).where(Consultation.service_id == svc.id)) or 0
    if used:
        svc.is_active = False
        db.commit()
        return {"deleted": False, "deactivated": True}
    db.delete(svc)
    db.commit()
    return {"deleted": True, "deactivated": False}


# ------------------------------------------------------------- availability
@router.get("/availability", response_model=list[AvailabilityOut])
def get_availability(sp: Specialist = Depends(get_current_specialist)):
    return sp.availability


@router.put("/availability", response_model=list[AvailabilityOut])
def replace_availability(
    body: AvailabilityReplaceIn, sp: Specialist = Depends(get_current_specialist), db: Session = Depends(get_db)
):
    sp.availability = [Availability(**s.model_dump()) for s in body.slots]
    db.commit()
    return sp.availability


# ------------------------------------------------------- dashboard / money
def _sum(db: Session, column, *conditions) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(column), 0)).where(*conditions)) or 0)


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(sp: Specialist = Depends(get_current_specialist), db: Session = Depends(get_db)):
    def count(*statuses: str) -> int:
        return db.scalar(
            select(func.count(Consultation.id)).where(Consultation.specialist_id == sp.id, Consultation.status.in_(statuses))
        ) or 0

    return DashboardOut(
        verification_status=sp.verification_status,
        is_online=sp.is_online,
        rating_avg=sp.rating_avg,
        rating_count=sp.rating_count,
        consultation_count=sp.consultation_count,
        pending_requests=count("pending"),
        upcoming=count("scheduled", "in_progress"),
        completed=count("completed"),
        net_earnings=_sum(db, Transaction.specialist_amount, Transaction.specialist_id == sp.id, Transaction.status == "completed"),
        in_escrow=_sum(db, Transaction.specialist_amount, Transaction.specialist_id == sp.id, Transaction.status == "held"),
    )


@router.get("/earnings", response_model=EarningsOut)
def earnings(sp: Specialist = Depends(get_current_specialist), db: Session = Depends(get_db)):
    mine = Transaction.specialist_id == sp.id
    return EarningsOut(
        commission_percent=get_settings().platform_commission_percent,
        gross_released=_sum(db, Transaction.amount, mine, Transaction.status == "completed"),
        platform_fees=_sum(db, Transaction.platform_fee, mine, Transaction.status == "completed"),
        net_released=_sum(db, Transaction.specialist_amount, mine, Transaction.status == "completed"),
        in_escrow=_sum(db, Transaction.specialist_amount, mine, Transaction.status == "held"),
        refunded=_sum(db, Transaction.amount, mine, Transaction.status == "refunded"),
    )


@router.get("/transactions", response_model=Page[TransactionOut])
def my_transactions(
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
    sp: Specialist = Depends(get_current_specialist),
    db: Session = Depends(get_db),
):
    stmt = select(Transaction).where(Transaction.specialist_id == sp.id).order_by(Transaction.created_at.desc(), Transaction.id)
    if status:
        stmt = stmt.where(Transaction.status == status)
    params = PageParams(page, page_size)
    rows, total = paginate(db, stmt, params)
    return make_page([TransactionOut.model_validate(t) for t in rows], total, params)
