from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.enums import CredentialStatus, CredentialType, ServiceFormat, VerificationStatus
from app.schemas.common import ORM, Phone, ShortText


class CategoryOut(ORM):
    id: str
    name_uz: str
    name_ru: str
    description_uz: str | None
    description_ru: str | None
    icon: str | None
    sort_order: int


class WorkplaceEntry(BaseModel):
    company: ShortText
    position: ShortText
    start_year: int = Field(ge=1950, le=2100)
    end_year: int | None = Field(default=None, ge=1950, le=2100)

    @model_validator(mode="after")
    def _order(self):
        if self.end_year is not None and self.end_year < self.start_year:
            raise ValueError("end_year start_year dan oldin bo'lishi mumkin emas")
        return self


# ---------------------------------------------------------------- services
class ServiceOut(ORM):
    id: str
    specialist_id: str
    name: str
    description: str | None
    duration_minutes: int
    price: int
    currency: str
    format: ServiceFormat
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ServiceIn(BaseModel):
    name: ShortText
    description: str | None = Field(default=None, max_length=2000)
    duration_minutes: int = Field(ge=5, le=480)
    price: int = Field(gt=0, le=100_000_000)
    format: ServiceFormat = "chat"
    is_active: bool = True


class ServiceUpdate(BaseModel):
    name: ShortText | None = None
    description: str | None = Field(default=None, max_length=2000)
    duration_minutes: int | None = Field(default=None, ge=5, le=480)
    price: int | None = Field(default=None, gt=0, le=100_000_000)
    format: ServiceFormat | None = None
    is_active: bool | None = None


# -------------------------------------------------------------- credentials
class CredentialOut(ORM):
    id: str
    specialist_id: str
    credential_type: CredentialType
    title: str
    issuer: str | None
    issue_date: date | None
    expiry_date: date | None
    document_url: str | None
    verification_status: CredentialStatus
    admin_notes: str | None
    created_at: datetime


class CredentialPublic(ORM):
    """What visitors see: only verified credentials, without documents or admin notes."""

    id: str
    credential_type: CredentialType
    title: str
    issuer: str | None
    issue_date: date | None
    expiry_date: date | None


class CredentialIn(BaseModel):
    credential_type: CredentialType
    title: ShortText
    issuer: str | None = Field(default=None, max_length=200)
    issue_date: date | None = None
    expiry_date: date | None = None
    document_url: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _dates(self):
        if self.issue_date and self.expiry_date and self.expiry_date < self.issue_date:
            raise ValueError("expiry_date issue_date dan oldin bo'lishi mumkin emas")
        return self


class CredentialUpdate(BaseModel):
    title: ShortText | None = None
    issuer: str | None = Field(default=None, max_length=200)
    issue_date: date | None = None
    expiry_date: date | None = None
    document_url: str | None = Field(default=None, max_length=2000)


# ------------------------------------------------------------- availability
class AvailabilityOut(ORM):
    id: str
    day_of_week: int
    start_time: time
    end_time: time
    is_available: bool


class AvailabilitySlotIn(BaseModel):
    day_of_week: int = Field(ge=0, le=6)  # 0 = Sunday
    start_time: time
    end_time: time
    is_available: bool = True

    @model_validator(mode="after")
    def _order(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time start_time dan keyin bo'lishi kerak")
        return self


class AvailabilityReplaceIn(BaseModel):
    slots: list[AvailabilitySlotIn] = Field(max_length=42)

    @model_validator(mode="after")
    def _no_overlap(self):
        by_day: dict[int, list[AvailabilitySlotIn]] = {}
        for s in self.slots:
            by_day.setdefault(s.day_of_week, []).append(s)
        for day, slots in by_day.items():
            slots.sort(key=lambda s: s.start_time)
            for a, b in zip(slots, slots[1:]):
                if b.start_time < a.end_time:
                    raise ValueError(f"{day}-kun uchun vaqt oralig'lari kesishmoqda")
        return self


# -------------------------------------------------------------- specialists
class SpecialistSummary(ORM):
    """Public card. Contact details are intentionally absent."""

    id: str
    full_name: str
    avatar_url: str | None
    bio: str | None
    region: str | None
    languages: list[str]
    experience_years: int
    education: str | None
    university: str | None
    graduation_year: int | None
    license_number: str | None
    chamber_name: str | None
    is_online: bool
    rating_avg: float
    rating_count: int
    consultation_count: int
    categories: list[CategoryOut]
    services: list[ServiceOut]


class SpecialistDetail(SpecialistSummary):
    previous_workplaces: list[WorkplaceEntry]
    credentials: list[CredentialPublic]
    availability: list[AvailabilityOut]
    created_at: datetime


class SpecialistMini(ORM):
    id: str
    full_name: str
    avatar_url: str | None
    region: str | None
    is_online: bool
    rating_avg: float
    license_number: str | None


class SpecialistSelf(SpecialistSummary):
    """The specialist's own view (and the admin's): includes contact data and moderation state."""

    user_id: str
    phone: str
    email: str
    previous_workplaces: list[WorkplaceEntry]
    verification_status: VerificationStatus
    admin_notes: str | None
    credentials: list[CredentialOut]
    created_at: datetime
    updated_at: datetime


class SpecialistUpdate(BaseModel):
    full_name: ShortText | None = None
    phone: Phone | None = None
    avatar_url: str | None = Field(default=None, max_length=2000)
    bio: str | None = Field(default=None, max_length=4000)
    region: str | None = None
    languages: list[Literal["uz", "ru", "en", "kk", "tg"]] | None = Field(default=None, max_length=5)
    experience_years: int | None = Field(default=None, ge=0, le=70)
    education: str | None = Field(default=None, max_length=200)
    university: str | None = Field(default=None, max_length=200)
    graduation_year: int | None = Field(default=None, ge=1950, le=2100)
    previous_workplaces: list[WorkplaceEntry] | None = Field(default=None, max_length=20)
    license_number: str | None = Field(default=None, max_length=64)
    chamber_name: str | None = Field(default=None, max_length=200)

    @field_validator("license_number")
    @classmethod
    def _license(cls, v: str | None) -> str | None:
        return v.strip().upper() if v else v


class CategoriesIn(BaseModel):
    category_ids: list[str] = Field(min_length=1, max_length=10)


class OnlineIn(BaseModel):
    is_online: bool


class DashboardOut(BaseModel):
    verification_status: VerificationStatus
    is_online: bool
    rating_avg: float
    rating_count: int
    consultation_count: int
    pending_requests: int
    upcoming: int
    completed: int
    net_earnings: int
    in_escrow: int
    currency: str = "UZS"


class EarningsOut(BaseModel):
    commission_percent: int
    gross_released: int
    platform_fees: int
    net_released: int
    in_escrow: int
    refunded: int
    currency: str = "UZS"
