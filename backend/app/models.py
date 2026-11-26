"""SQLAlchemy models. Mirrors supabase/migrations/001_initial_schema.sql.

Differences from the Supabase schema (intentional):
- `users` replaces Supabase's auth.users (email + password hash + is_active).
- IDs are string UUIDs and list columns are JSON so the schema runs on SQLite and PostgreSQL.
- Money columns are integer UZS (whole sums), not numeric(12,2).
- specialists gained license_number / chamber_name (present in types.ts, missing in SQL).
"""

import uuid
from datetime import date, datetime, time
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app import enums as e
from app.core.utils import utcnow
from app.db.types import UTCDateTime


def new_id() -> str:
    return str(uuid.uuid4())


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow, nullable=False)


# ---------------------------------------------------------------- identity
class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)

    profile: Mapped["Profile"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")
    specialist: Mapped["Specialist | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class Profile(Base, TimestampMixin):
    __tablename__ = "profiles"
    __table_args__ = (CheckConstraint(e.in_list("role", e.UserRole), name="ck_profiles_role"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32))
    email: Mapped[str | None] = mapped_column(String(320))
    avatar_url: Mapped[str | None] = mapped_column(Text)
    region: Mapped[str | None] = mapped_column(String(64))
    preferred_language: Mapped[str] = mapped_column(String(2), default="uz", nullable=False)
    role: Mapped[str] = mapped_column(String(16), default="user", nullable=False, index=True)

    user: Mapped[User] = relationship(back_populates="profile")


# --------------------------------------------------------------- catalogue
class LegalCategory(Base):
    __tablename__ = "legal_categories"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name_uz: Mapped[str] = mapped_column(String(100), nullable=False)
    name_ru: Mapped[str] = mapped_column(String(100), nullable=False)
    description_uz: Mapped[str | None] = mapped_column(Text)
    description_ru: Mapped[str | None] = mapped_column(Text)
    icon: Mapped[str | None] = mapped_column(String(50))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


specialist_categories = Table(
    "specialist_categories",
    Base.metadata,
    Column("specialist_id", ForeignKey("specialists.id", ondelete="CASCADE"), primary_key=True),
    Column("category_id", ForeignKey("legal_categories.id", ondelete="CASCADE"), primary_key=True),
)


class Specialist(Base, TimestampMixin):
    __tablename__ = "specialists"
    __table_args__ = (
        CheckConstraint(e.in_list("verification_status", e.VerificationStatus), name="ck_specialists_status"),
        Index("idx_specialists_status", "verification_status"),
        Index("idx_specialists_region", "region"),
        Index("idx_specialists_rating", "rating_avg"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(Text)
    bio: Mapped[str | None] = mapped_column(Text)
    region: Mapped[str | None] = mapped_column(String(64))
    languages: Mapped[list[str]] = mapped_column(JSON, default=lambda: ["uz"])
    experience_years: Mapped[int] = mapped_column(Integer, default=0)
    education: Mapped[str | None] = mapped_column(String(200))
    university: Mapped[str | None] = mapped_column(String(200))
    graduation_year: Mapped[int | None] = mapped_column(Integer)
    previous_workplaces: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    license_number: Mapped[str | None] = mapped_column(String(64), unique=True)
    chamber_name: Mapped[str | None] = mapped_column(String(200))
    verification_status: Mapped[str] = mapped_column(String(20), default="draft", nullable=False)
    admin_notes: Mapped[str | None] = mapped_column(Text)
    is_online: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rating_avg: Mapped[float] = mapped_column(default=0.0, nullable=False)
    rating_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    consultation_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    user: Mapped[User] = relationship(back_populates="specialist")
    categories: Mapped[list[LegalCategory]] = relationship(
        secondary=specialist_categories, order_by="LegalCategory.sort_order", lazy="selectin"
    )
    services: Mapped[list["Service"]] = relationship(
        back_populates="specialist", cascade="all, delete-orphan", order_by="Service.price", lazy="selectin"
    )
    credentials: Mapped[list["SpecialistCredential"]] = relationship(
        back_populates="specialist", cascade="all, delete-orphan", order_by="SpecialistCredential.created_at"
    )
    availability: Mapped[list["Availability"]] = relationship(
        back_populates="specialist",
        cascade="all, delete-orphan",
        order_by="[Availability.day_of_week, Availability.start_time]",
    )


class SpecialistCredential(Base):
    __tablename__ = "specialist_credentials"
    __table_args__ = (
        CheckConstraint(e.in_list("credential_type", e.CredentialType), name="ck_credentials_type"),
        CheckConstraint(e.in_list("verification_status", e.CredentialStatus), name="ck_credentials_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    specialist_id: Mapped[str] = mapped_column(
        ForeignKey("specialists.id", ondelete="CASCADE"), nullable=False, index=True
    )
    credential_type: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    issuer: Mapped[str | None] = mapped_column(String(200))
    issue_date: Mapped[date | None] = mapped_column(Date)
    expiry_date: Mapped[date | None] = mapped_column(Date)
    document_url: Mapped[str | None] = mapped_column(Text)
    verification_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    admin_notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)

    specialist: Mapped[Specialist] = relationship(back_populates="credentials")


class Service(Base, TimestampMixin):
    __tablename__ = "services"
    __table_args__ = (
        CheckConstraint(e.in_list("format", e.ServiceFormat), name="ck_services_format"),
        CheckConstraint("price > 0", name="ck_services_price"),
        CheckConstraint("duration_minutes > 0", name="ck_services_duration"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    specialist_id: Mapped[str] = mapped_column(
        ForeignKey("specialists.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="UZS", nullable=False)
    format: Mapped[str] = mapped_column(String(10), default="chat", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    specialist: Mapped[Specialist] = relationship(back_populates="services")


class Availability(Base):
    """Weekly working hours. day_of_week: 0 = Sunday ... 6 = Saturday (JS convention, see constants.ts)."""

    __tablename__ = "availability"
    __table_args__ = (CheckConstraint("day_of_week BETWEEN 0 AND 6", name="ck_availability_dow"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    specialist_id: Mapped[str] = mapped_column(
        ForeignKey("specialists.id", ondelete="CASCADE"), nullable=False, index=True
    )
    day_of_week: Mapped[int] = mapped_column(Integer, nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    specialist: Mapped[Specialist] = relationship(back_populates="availability")


# ---------------------------------------------------------------------- AI
class AIConversation(Base, TimestampMixin):
    __tablename__ = "ai_conversations"
    __table_args__ = (CheckConstraint(e.in_list("status", e.ConversationStatus), name="ck_ai_conv_status"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str | None] = mapped_column(String(200))
    legal_category_id: Mapped[str | None] = mapped_column(ForeignKey("legal_categories.id"))
    status: Mapped[str] = mapped_column(String(10), default="active", nullable=False)

    messages: Mapped[list["AIMessage"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", order_by="AIMessage.created_at"
    )


class AIMessage(Base):
    __tablename__ = "ai_messages"
    __table_args__ = (CheckConstraint(e.in_list("role", e.AIRole), name="ck_ai_msg_role"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("ai_conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(10), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    sources: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    recommended_specialists: Mapped[list[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)

    conversation: Mapped[AIConversation] = relationship(back_populates="messages")


# ----------------------------------------------------------- consultations
class Consultation(Base, TimestampMixin):
    __tablename__ = "consultations"
    __table_args__ = (
        CheckConstraint(e.in_list("status", e.ConsultationStatus), name="ck_consultations_status"),
        Index("idx_consultations_user", "user_id"),
        Index("idx_consultations_specialist", "specialist_id"),
        Index("idx_consultations_status", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    specialist_id: Mapped[str] = mapped_column(ForeignKey("specialists.id", ondelete="CASCADE"), nullable=False)
    service_id: Mapped[str] = mapped_column(ForeignKey("services.id"), nullable=False)
    ai_conversation_id: Mapped[str | None] = mapped_column(ForeignKey("ai_conversations.id"))
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    scheduled_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    cancelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    cancellation_reason: Mapped[str | None] = mapped_column(Text)
    cancelled_by: Mapped[str | None] = mapped_column(String(36))
    meeting_link: Mapped[str | None] = mapped_column(Text)
    user_notes: Mapped[str | None] = mapped_column(Text)
    specialist_notes: Mapped[str | None] = mapped_column(Text)

    user: Mapped[User] = relationship()
    specialist: Mapped[Specialist] = relationship()
    service: Mapped[Service] = relationship()
    transaction: Mapped["Transaction | None"] = relationship(
        back_populates="consultation", uselist=False, cascade="all, delete-orphan"
    )
    review: Mapped["Review | None"] = relationship(
        back_populates="consultation", uselist=False, cascade="all, delete-orphan"
    )

    @property
    def client(self) -> "Profile":
        return self.user.profile

    @property
    def has_review(self) -> bool:
        return self.review is not None


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    consultation_id: Mapped[str] = mapped_column(
        ForeignKey("consultations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sender_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    content: Mapped[str | None] = mapped_column(Text)
    attachment_url: Mapped[str | None] = mapped_column(Text)
    attachment_name: Mapped[str | None] = mapped_column(String(255))
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)


class Transaction(Base, TimestampMixin):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint(e.in_list("status", e.TransactionStatus), name="ck_transactions_status"),
        CheckConstraint("amount >= 0 AND platform_fee >= 0 AND specialist_amount >= 0", name="ck_transactions_amounts"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    consultation_id: Mapped[str] = mapped_column(
        ForeignKey("consultations.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    specialist_id: Mapped[str] = mapped_column(ForeignKey("specialists.id"), nullable=False, index=True)
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    platform_fee: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    specialist_amount: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="UZS", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False, index=True)
    payment_provider: Mapped[str | None] = mapped_column(String(32))
    payment_id: Mapped[str | None] = mapped_column(String(128))

    consultation: Mapped[Consultation] = relationship(back_populates="transaction")


class Review(Base, TimestampMixin):
    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="ck_reviews_rating"),
        CheckConstraint(e.in_list("status", e.ReviewStatus), name="ck_reviews_status"),
        UniqueConstraint("consultation_id", name="uq_reviews_consultation"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    consultation_id: Mapped[str] = mapped_column(ForeignKey("consultations.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    specialist_id: Mapped[str] = mapped_column(ForeignKey("specialists.id"), nullable=False, index=True)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text)
    specialist_reply: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="active", nullable=False)

    consultation: Mapped[Consultation] = relationship(back_populates="review")
    user: Mapped[User] = relationship()

    @property
    def reviewer_name(self) -> str:
        """Public display name: first name + last initial (privacy)."""
        parts = (self.user.profile.full_name if self.user and self.user.profile else "").split()
        if not parts:
            return "Foydalanuvchi"
        return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][0]}."


# ------------------------------------------------------------ operational
class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str | None] = mapped_column(Text)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)


class Complaint(Base, TimestampMixin):
    __tablename__ = "complaints"
    __table_args__ = (
        CheckConstraint(e.in_list("type", e.ComplaintType), name="ck_complaints_type"),
        CheckConstraint(e.in_list("status", e.ComplaintStatus), name="ck_complaints_status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    reporter_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    reported_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    consultation_id: Mapped[str | None] = mapped_column(ForeignKey("consultations.id"))
    review_id: Mapped[str | None] = mapped_column(ForeignKey("reviews.id"))
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False, index=True)
    admin_notes: Mapped[str | None] = mapped_column(Text)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_type: Mapped[str | None] = mapped_column(String(50))
    entity_id: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    ip_address: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
