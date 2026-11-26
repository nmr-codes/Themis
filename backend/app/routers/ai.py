import time

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.deps import get_current_user, get_optional_user
from app.core.errors import bad_request, not_found
from app.core.ratelimit import rate_limit
from app.core.utils import PageParams, make_page, paginate
from app.db.session import get_db
from app.models import AIConversation, User
from app.schemas.common import Message, Page
from app.schemas.misc import (
    AIChatIn,
    AIChatOut,
    AIConversationDetail,
    AIConversationOut,
    AIConversationUpdate,
    AIResponseOut,
    AISourceOut,
    StructuredSections,
)
from app.services import ai as ai_service

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/chat", response_model=AIChatOut, dependencies=[Depends(rate_limit("ai-chat", 20))])
def chat(body: AIChatIn, user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    """Legal triage. Works anonymously (nothing stored); signed-in users get a saved conversation."""
    message = body.message.strip()
    if not message:
        # min_length passes whitespace-only strings, so check again after stripping
        raise bad_request("Xabar matni kiritilmadi", "empty_message")

    analysis, engine = ai_service.analyze(message, body.history)
    specialists = ai_service.recommend_specialists(db, analysis["category"], body.region)

    conversation_id = body.conversation_id or f"conv-{int(time.time() * 1000)}"
    persisted = False
    if user is not None:
        conv = ai_service.persist_exchange(
            db, user.id, body.conversation_id, message, analysis, [s["id"] for s in specialists]
        )
        db.commit()
        conversation_id, persisted = conv.id, True

    sections = analysis.get("structured_sections")
    return AIChatOut(
        conversation_id=conversation_id,
        persisted=persisted,
        engine=engine,
        response=AIResponseOut(
            content=analysis["content"],
            category=analysis["category"],
            sources=[AISourceOut(**s) for s in analysis["sources"]],
            needs_specialist=analysis["needs_specialist"],
            recommended_specialists=specialists,
            structured_sections=StructuredSections(**sections) if sections else None,
        ),
    )


def _own_conversation(db: Session, user: User, conversation_id: str) -> AIConversation:
    conv = db.scalar(
        select(AIConversation).where(AIConversation.id == conversation_id).options(selectinload(AIConversation.messages))
    )
    if conv is None or conv.user_id != user.id:
        raise not_found("Suhbat topilmadi")
    return conv


@router.get("/conversations", response_model=Page[AIConversationOut])
def list_conversations(page: int = 1, page_size: int = 20, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(AIConversation).where(AIConversation.user_id == user.id).order_by(
        AIConversation.updated_at.desc(), AIConversation.id
    )
    params = PageParams(page, page_size)
    rows, total = paginate(db, stmt, params)
    return make_page([AIConversationOut.model_validate(c) for c in rows], total, params)


@router.get("/conversations/{conversation_id}", response_model=AIConversationDetail)
def get_conversation(conversation_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _own_conversation(db, user, conversation_id)


@router.patch("/conversations/{conversation_id}", response_model=AIConversationOut)
def update_conversation(
    conversation_id: str, body: AIConversationUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    conv = _own_conversation(db, user, conversation_id)
    for key, value in body.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(conv, key, value)
    db.commit()
    return conv


@router.delete("/conversations/{conversation_id}", response_model=Message)
def delete_conversation(conversation_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = _own_conversation(db, user, conversation_id)
    db.delete(conv)
    db.commit()
    return Message(message="Suhbat o'chirildi")
