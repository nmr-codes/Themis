from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, field_validator

from app.enums import PreferredLanguage, UserRole
from app.schemas.common import ORM, Phone, ShortText


def _check_password(value: str) -> str:
    if len(value) < 8 or len(value) > 128:
        raise ValueError("Parol 8 dan 128 gacha belgidan iborat bo'lishi kerak")
    if not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
        raise ValueError("Parolda kamida bitta harf va bitta raqam bo'lishi kerak")
    return value


class RegisterIn(BaseModel):
    email: EmailStr
    password: str
    full_name: ShortText
    # The frontend's demo personas call regular users "client".
    role: Literal["user", "client", "specialist"] = "user"
    phone: Phone | None = None
    region: str | None = None
    preferred_language: PreferredLanguage = "uz"

    @field_validator("password")
    @classmethod
    def _pw(cls, v: str) -> str:
        return _check_password(v)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return v.lower()


class LoginIn(BaseModel):
    email: EmailStr
    password: str

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return v.lower()


class RefreshIn(BaseModel):
    refresh_token: str


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _pw(cls, v: str) -> str:
        return _check_password(v)


class ProfileOut(ORM):
    id: str
    user_id: str
    full_name: str
    phone: str | None
    email: str | None
    avatar_url: str | None
    region: str | None
    preferred_language: PreferredLanguage
    role: UserRole
    created_at: datetime
    updated_at: datetime


class ProfileUpdate(BaseModel):
    full_name: ShortText | None = None
    phone: Phone | None = None
    region: str | None = None
    avatar_url: str | None = None
    preferred_language: PreferredLanguage | None = None


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class AuthOut(BaseModel):
    tokens: TokenOut
    profile: ProfileOut
    specialist_id: str | None = None
