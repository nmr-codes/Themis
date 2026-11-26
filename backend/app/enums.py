"""Enumerations shared by models and schemas. Values match src/lib/types.ts."""

from typing import Literal, get_args

UserRole = Literal["user", "specialist", "admin"]
PreferredLanguage = Literal["uz", "ru"]
VerificationStatus = Literal["draft", "pending", "approved", "revision_needed", "rejected", "suspended"]
ConsultationStatus = Literal[
    "pending", "accepted", "scheduled", "in_progress", "completed", "cancelled", "disputed"
]
TransactionStatus = Literal[
    "pending", "paid", "held", "completed", "refund_pending", "refunded", "disputed"
]
CredentialType = Literal["diploma", "license", "certificate", "id_document", "other"]
CredentialStatus = Literal["pending", "verified", "rejected"]
ServiceFormat = Literal["chat", "video", "audio", "written"]
ReviewStatus = Literal["active", "flagged", "removed"]
ComplaintType = Literal["specialist", "user", "review", "consultation", "other"]
ComplaintStatus = Literal["open", "investigating", "resolved", "dismissed"]
AIRole = Literal["user", "assistant", "system"]
ConversationStatus = Literal["active", "closed"]


def values(literal) -> tuple[str, ...]:
    return get_args(literal)


def in_list(column: str, literal) -> str:
    """SQL CHECK expression: column IN ('a','b',...)."""
    return "{} IN ({})".format(column, ", ".join("'{}'".format(v) for v in values(literal)))
