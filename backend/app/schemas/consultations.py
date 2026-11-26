from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field, model_validator

from app.enums import ConsultationStatus, ReviewStatus, TransactionStatus
from app.schemas.common import ORM, LongText
from app.schemas.specialists import ServiceOut, SpecialistMini


class ClientMini(ORM):
    user_id: str
    full_name: str
    avatar_url: str | None
    region: str | None


class TransactionOut(ORM):
    id: str
    consultation_id: str
    user_id: str
    specialist_id: str
    amount: int
    platform_fee: int
    specialist_amount: int
    currency: str
    status: TransactionStatus
    payment_provider: str | None
    payment_id: str | None
    created_at: datetime
    updated_at: datetime


class ReviewOut(ORM):
    id: str
    consultation_id: str
    specialist_id: str
    rating: int
    comment: str | None
    specialist_reply: str | None
    status: ReviewStatus
    reviewer_name: str
    created_at: datetime
    updated_at: datetime


class ConsultationOut(ORM):
    id: str
    user_id: str
    specialist_id: str
    service_id: str
    ai_conversation_id: str | None
    status: ConsultationStatus
    scheduled_at: datetime | None
    started_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None
    cancellation_reason: str | None
    meeting_link: str | None
    user_notes: str | None
    specialist_notes: str | None
    created_at: datetime
    updated_at: datetime
    specialist: SpecialistMini
    service: ServiceOut
    client: ClientMini
    transaction: TransactionOut | None
    review: ReviewOut | None
    has_review: bool


class ConsultationCreate(BaseModel):
    service_id: str
    scheduled_at: AwareDatetime
    user_notes: str | None = Field(default=None, max_length=4000)
    ai_conversation_id: str | None = None
    # Optional: lets the client assert which specialist it believes it is booking.
    specialist_id: str | None = None


class ReasonIn(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)


class RequiredReasonIn(BaseModel):
    reason: LongText


class CompleteIn(BaseModel):
    specialist_notes: str | None = Field(default=None, max_length=4000)


class NotesIn(BaseModel):
    notes: str = Field(max_length=4000)


class PayIn(BaseModel):
    provider: Literal["mock", "payme", "click"] = "mock"


class ChatMessageIn(BaseModel):
    content: str | None = Field(default=None, max_length=4000)
    attachment_url: str | None = Field(default=None, max_length=2000)
    attachment_name: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def _non_empty(self):
        if self.content is not None:
            self.content = self.content.strip() or None
        if not self.content and not self.attachment_url:
            raise ValueError("Xabar matni yoki biriktirma kerak")
        if self.attachment_url and not self.attachment_url.lower().startswith(("https://", "http://")):
            raise ValueError("attachment_url http(s) manzil bo'lishi kerak")
        return self


class ChatMessageOut(ORM):
    id: str
    consultation_id: str
    sender_id: str
    content: str | None
    attachment_url: str | None
    attachment_name: str | None
    is_read: bool
    created_at: datetime


class ReviewCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=2000)


class ReviewReplyIn(BaseModel):
    reply: LongText
