from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.core.errors import AppError, bad_request, conflict, unauthorized
from app.core.ratelimit import rate_limit
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.db.session import get_db
from app.models import Profile, Specialist, User
from app.schemas.auth import (
    AuthOut,
    ChangePasswordIn,
    LoginIn,
    ProfileOut,
    ProfileUpdate,
    RefreshIn,
    RegisterIn,
    TokenOut,
)
from app.schemas.common import Message

router = APIRouter(prefix="/auth", tags=["auth"])

# Verified against when the email is unknown, so response time does not reveal which emails exist.
_DUMMY_HASH = hash_password("not-a-real-password-1")


def issue_tokens(user_id: str) -> TokenOut:
    return TokenOut(
        access_token=create_access_token(user_id),
        refresh_token=create_refresh_token(user_id),
        expires_in=get_settings().access_token_minutes * 60,
    )


def _auth_out(db: Session, user: User) -> AuthOut:
    spec_id = db.scalar(select(Specialist.id).where(Specialist.user_id == user.id))
    return AuthOut(tokens=issue_tokens(user.id), profile=ProfileOut.model_validate(user.profile), specialist_id=spec_id)


@router.post("/register", response_model=AuthOut, status_code=201, dependencies=[Depends(rate_limit("register", 10))])
def register(body: RegisterIn, db: Session = Depends(get_db)):
    role = "specialist" if body.role == "specialist" else "user"
    if role == "specialist" and not body.phone:
        raise bad_request("Advokat sifatida ro'yxatdan o'tish uchun telefon raqami kerak", "phone_required")
    if db.scalar(select(User.id).where(User.email == body.email)):
        raise conflict("Bu elektron pochta allaqachon ro'yxatdan o'tgan", "email_taken")

    user = User(email=body.email, password_hash=hash_password(body.password))
    user.profile = Profile(
        full_name=body.full_name,
        phone=body.phone,
        email=body.email,
        region=body.region,
        preferred_language=body.preferred_language,
        role=role,
    )
    if role == "specialist":
        user.specialist = Specialist(
            full_name=body.full_name, phone=body.phone, email=body.email, region=body.region, languages=[body.preferred_language]
        )
    db.add(user)
    db.commit()
    return _auth_out(db, user)


@router.post("/login", response_model=AuthOut, dependencies=[Depends(rate_limit("login", 15))])
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email))
    ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if not user or not ok:
        raise unauthorized("Elektron pochta yoki parol noto'g'ri", "invalid_credentials")
    if not user.is_active:
        raise AppError(403, "account_disabled", "Hisob o'chirilgan")
    return _auth_out(db, user)


@router.post("/refresh", response_model=TokenOut, dependencies=[Depends(rate_limit("refresh", 30))])
def refresh(body: RefreshIn, db: Session = Depends(get_db)):
    user_id = decode_token(body.refresh_token, "refresh")
    user = db.get(User, user_id) if user_id else None
    if user is None or not user.is_active:
        raise unauthorized("Refresh token yaroqsiz", "invalid_token")
    return issue_tokens(user.id)


@router.get("/me", response_model=AuthOut)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _auth_out(db, user)


@router.patch("/me", response_model=ProfileOut)
def update_me(body: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    changes = body.model_dump(exclude_unset=True)
    if "full_name" in changes and changes["full_name"] is None:
        raise bad_request("full_name bo'sh bo'lishi mumkin emas")
    for key, value in changes.items():
        setattr(user.profile, key, value)
    spec = db.scalar(select(Specialist).where(Specialist.user_id == user.id))
    if spec is not None:  # keep the public specialist card in sync with shared fields
        for key in ("full_name", "phone", "region", "avatar_url"):
            if key in changes and changes[key] is not None:
                setattr(spec, key, changes[key])
    db.commit()
    return user.profile


@router.post("/change-password", response_model=Message)
def change_password(body: ChangePasswordIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise bad_request("Joriy parol noto'g'ri", "wrong_password")
    user.password_hash = hash_password(body.new_password)
    db.commit()
    return Message(message="Parol yangilandi")
