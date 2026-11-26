"""Reference data, admin bootstrap and demo data.

    python -m app.seed            # create tables, categories, and demo data (development only)
"""

import json
import logging
from datetime import datetime, time, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import SessionLocal, engine
from app.models import (
    Availability,
    Base,
    Consultation,
    LegalCategory,
    Profile,
    Review,
    Service,
    Specialist,
    SpecialistCredential,
    Transaction,
    User,
)
from app.services.common import compute_fee, recompute_rating

log = logging.getLogger("themis.seed")
DATA = Path(__file__).resolve().parent / "data"
DEMO_PASSWORD = "Demo12345!"


def _json(name: str):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def _dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def ensure_categories(db: Session) -> None:
    existing = {c.id for c in db.scalars(select(LegalCategory))}
    for c in _json("reference.json")["categories"]:
        if c["id"] not in existing:
            db.add(LegalCategory(**{k: c.get(k) for k in (
                "id", "name_uz", "name_ru", "description_uz", "description_ru", "icon", "sort_order")}))
    db.commit()


def ensure_admin(db: Session, email: str, password: str) -> User:
    email = email.lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, password_hash=hash_password(password))
        user.profile = Profile(full_name="Administrator", email=email, role="admin")
        db.add(user)
        db.commit()
    return user


def _ensure_user(db: Session, email: str, name: str, role: str, region: str | None = None, phone: str | None = None) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, password_hash=hash_password(DEMO_PASSWORD))
        user.profile = Profile(full_name=name, email=email, role=role, region=region, phone=phone)
        db.add(user)
        db.flush()
    return user


def seed_demo(db: Session) -> None:
    if get_settings().is_production:
        raise RuntimeError("Demo data must never be seeded in production")

    ensure_admin(db, "admin@themis.uz", DEMO_PASSWORD)
    _ensure_user(db, "mijoz@themis.uz", "Dilshod Aliyev", "user", "tashkent_city", "+998901112233")

    categories = {c.id: c for c in db.scalars(select(LegalCategory))}
    for data in _json("seed_specialists.json"):
        if db.get(Specialist, data["id"]):
            continue
        user = _ensure_user(db, data["email"], data["full_name"], "specialist", data.get("region"), data.get("phone"))
        sp = Specialist(
            id=data["id"],
            user_id=user.id,
            full_name=data["full_name"],
            phone=data["phone"],
            email=data["email"],
            bio=data.get("bio"),
            region=data.get("region"),
            languages=data.get("languages") or ["uz"],
            experience_years=data.get("experience_years", 0),
            education=data.get("education"),
            university=data.get("university"),
            graduation_year=data.get("graduation_year"),
            previous_workplaces=data.get("previous_workplaces") or [],
            license_number=data.get("license_number"),
            chamber_name=data.get("chamber_name"),
            verification_status=data["verification_status"],
            admin_notes=data.get("admin_notes"),
            is_online=bool(data.get("is_online")) and data["verification_status"] == "approved",
            consultation_count=data.get("consultation_count", 0),
        )
        sp.categories = [categories[c] for c in data["category_ids"] if c in categories]
        for s in data["services"]:
            sp.services.append(
                Service(
                    id=s["id"], name=s["name"], description=s.get("description"),
                    duration_minutes=s["duration_minutes"], price=int(s["price"]),
                    currency=s.get("currency", "UZS"), format=s.get("format", "chat"), is_active=s.get("is_active", True),
                )
            )
        approved = sp.verification_status == "approved"
        if sp.license_number:
            sp.credentials.append(
                SpecialistCredential(
                    credential_type="license", title=f"Advokatlik litsenziyasi {sp.license_number}",
                    issuer=sp.chamber_name, verification_status="verified" if approved else "pending",
                )
            )
        if approved:
            for dow in range(1, 6):
                sp.availability.append(Availability(day_of_week=dow, start_time=time(9, 0), end_time=time(18, 0)))
        db.add(sp)
        db.flush()

        for i, rev in enumerate(data.get("reviews") or [], start=1):
            reviewer = _ensure_user(db, f"mijoz{data['id']}-{i}@themis.uz", f"Mijoz {i}", "user")
            service = sp.services[0]
            done_at = _dt(rev["created_at"]) - timedelta(days=1)
            fee, net = compute_fee(service.price, get_settings().platform_commission_percent)
            consultation = Consultation(
                user_id=reviewer.id, specialist_id=sp.id, service_id=service.id, status="completed",
                scheduled_at=done_at, started_at=done_at, completed_at=done_at + timedelta(minutes=service.duration_minutes),
            )
            consultation.transaction = Transaction(
                user_id=reviewer.id, specialist_id=sp.id, amount=service.price, platform_fee=fee, specialist_amount=net,
                currency=service.currency, status="completed", payment_provider="mock", payment_id=f"mock_seed_{data['id']}_{i}",
            )
            consultation.review = Review(
                user_id=reviewer.id, specialist_id=sp.id, rating=rev["rating"], comment=rev.get("comment"),
                specialist_reply=rev.get("specialist_reply"), status=rev.get("status", "active"),
            )
            db.add(consultation)
        db.flush()
        recompute_rating(db, sp.id)
    db.commit()


def init_db(seed_demo_data: bool = False) -> None:
    Base.metadata.create_all(engine)
    settings = get_settings()
    with SessionLocal() as db:
        ensure_categories(db)
        if settings.admin_email and settings.admin_password:
            ensure_admin(db, settings.admin_email, settings.admin_password)
        if seed_demo_data:
            seed_demo(db)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_db(seed_demo_data=True)
    print(f"Seeded. Demo logins: admin@themis.uz, mijoz@themis.uz, azizbek.r@themis.uz  /  password: {DEMO_PASSWORD}")
