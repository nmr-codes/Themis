from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.enums import (
    ComplaintStatus,
    ComplaintType,
    ConversationStatus,
    CredentialStatus,
    ReviewStatus,
    UserRole,
)
from app.schemas.common import ORM, LongText


# --------------------------------------------------------- notifications
class NotificationOut(ORM):
    id: str
    type: str
    title: str
    message: str | None
    data: dict[str, Any]
    is_read: bool
    created_at: datetime


# ------------------------------------------------------------- complaints
class ComplaintCreate(BaseModel):
    type: ComplaintType
    description: LongText
    reported_user_id: str | None = None
    consultation_id: str | None = None
    review_id: str | None = None


class ComplaintOut(ORM):
    id: str
    reporter_id: str
    reported_user_id: str | None
    consultation_id: str | None
    review_id: str | None
    type: ComplaintType
    description: str
    status: ComplaintStatus
    admin_notes: str | None
    created_at: datetime
    updated_at: datetime


class ComplaintAdminUpdate(BaseModel):
    status: ComplaintStatus | None = None
    admin_notes: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _something(self):
        if self.status is None and self.admin_notes is None:
            raise ValueError("status yoki admin_notes kerak")
        return self


# --------------------------------------------------------------------- AI
class AIChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: str | None = None
    history: list[dict[str, Any]] = Field(default_factory=list, max_length=50)
    region: str | None = None


class AISourceOut(BaseModel):
    title: str
    article: str | None = None
    url: str | None = None
    quote: str | None = None


class StructuredSections(BaseModel):
    issue_statement: str
    substantive_analysis: str
    action_steps: list[str]


class AIResponseOut(BaseModel):
    content: str
    category: str
    sources: list[AISourceOut]
    needs_specialist: bool
    recommended_specialists: list[dict[str, Any]]
    structured_sections: StructuredSections | None = None


class AIChatOut(BaseModel):
    conversation_id: str
    persisted: bool
    engine: Literal["openai", "rules"]
    response: AIResponseOut


class AIMessageOut(ORM):
    id: str
    conversation_id: str
    role: Literal["user", "assistant", "system"]
    content: str
    sources: list[dict[str, Any]]
    recommended_specialists: list[str]
    created_at: datetime


class AIConversationOut(ORM):
    id: str
    user_id: str
    title: str | None
    legal_category_id: str | None
    status: ConversationStatus
    created_at: datetime
    updated_at: datetime


class AIConversationDetail(AIConversationOut):
    messages: list[AIMessageOut]


class AIConversationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    status: ConversationStatus | None = None


# ------------------------------------------------------------------ admin
class AdminUserOut(BaseModel):
    id: str
    email: str
    is_active: bool
    full_name: str
    phone: str | None
    region: str | None
    role: UserRole
    created_at: datetime


class AdminUserUpdate(BaseModel):
    role: UserRole | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def _something(self):
        if self.role is None and self.is_active is None:
            raise ValueError("role yoki is_active kerak")
        return self


class VerificationDecisionIn(BaseModel):
    decision: Literal["approve", "reject", "request_revision", "suspend", "reinstate"]
    notes: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _notes(self):
        if self.decision in ("reject", "request_revision", "suspend") and not (self.notes or "").strip():
            raise ValueError("Bu qaror uchun izoh (notes) majburiy")
        return self


class CredentialDecisionIn(BaseModel):
    verification_status: CredentialStatus
    admin_notes: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _notes(self):
        if self.verification_status == "rejected" and not (self.admin_notes or "").strip():
            raise ValueError("Rad etish uchun izoh majburiy")
        return self


class ReviewModerationIn(BaseModel):
    status: ReviewStatus


class DisputeResolveIn(BaseModel):
    outcome: Literal["release", "refund"]
    notes: str | None = Field(default=None, max_length=2000)


class AuditLogOut(ORM):
    id: str
    user_id: str | None
    action: str
    entity_type: str | None
    entity_id: str | None
    details: dict[str, Any]
    ip_address: str | None
    created_at: datetime
