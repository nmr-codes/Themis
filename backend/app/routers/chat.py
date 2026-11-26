"""Consultation chat: REST history/post/read plus a WebSocket for live delivery.

The connection registry is in-process. Behind several workers, replace it with Redis pub/sub.
"""

import logging
from collections import defaultdict

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, user_from_token
from app.core.errors import AppError, conflict, forbidden
from app.core.utils import PageParams, make_page, paginate
from app.db.session import SessionLocal, get_db
from app.models import ChatMessage, Consultation, User
from app.schemas.common import Message, Page
from app.schemas.consultations import ChatMessageIn, ChatMessageOut
from app.services import consultations as svc

log = logging.getLogger("themis.chat")
router = APIRouter(tags=["chat"])

WRITABLE_STATUSES = ("scheduled", "in_progress")
READABLE_STATUSES = ("scheduled", "in_progress", "completed", "disputed", "cancelled")


class ConnectionManager:
    def __init__(self) -> None:
        self.rooms: dict[str, set[WebSocket]] = defaultdict(set)

    async def join(self, consultation_id: str, ws: WebSocket) -> None:
        self.rooms[consultation_id].add(ws)

    def leave(self, consultation_id: str, ws: WebSocket) -> None:
        room = self.rooms.get(consultation_id)
        if room:
            room.discard(ws)
            if not room:
                self.rooms.pop(consultation_id, None)

    async def broadcast(self, consultation_id: str, payload: dict) -> None:
        for ws in list(self.rooms.get(consultation_id, ())):
            try:
                await ws.send_json(payload)
            except Exception:  # dead socket; drop it
                self.leave(consultation_id, ws)


manager = ConnectionManager()


def _participant_consultation(db: Session, user: User, consultation_id: str) -> Consultation:
    c, role = svc.load_for_actor(db, user, consultation_id)
    if role == "admin":
        # Private attorney-client conversation: admins resolve disputes via notes/audit, not by reading chats.
        raise forbidden("Suhbatni faqat ishtirokchilar ko'ra oladi")
    return c


def _save_message(db: Session, user: User, consultation_id: str, body: ChatMessageIn) -> ChatMessageOut:
    c = _participant_consultation(db, user, consultation_id)
    if c.status not in WRITABLE_STATUSES:
        raise conflict("Bu konsultatsiyada xabar yuborib bo'lmaydi", "chat_closed")
    msg = ChatMessage(
        consultation_id=c.id,
        sender_id=user.id,
        content=body.content,
        attachment_url=body.attachment_url,
        attachment_name=body.attachment_name,
    )
    db.add(msg)
    db.commit()
    return ChatMessageOut.model_validate(msg)


@router.get("/consultations/{consultation_id}/messages", response_model=Page[ChatMessageOut])
def history(
    consultation_id: str,
    page: int = 1,
    page_size: int = 50,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = _participant_consultation(db, user, consultation_id)
    if c.status not in READABLE_STATUSES:
        return make_page([], 0, PageParams(page, page_size))
    stmt = select(ChatMessage).where(ChatMessage.consultation_id == c.id).order_by(ChatMessage.created_at, ChatMessage.id)
    params = PageParams(page, page_size)
    rows, total = paginate(db, stmt, params)
    return make_page([ChatMessageOut.model_validate(m) for m in rows], total, params)


@router.post("/consultations/{consultation_id}/messages", response_model=ChatMessageOut, status_code=201)
async def post_message(
    consultation_id: str,
    body: ChatMessageIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    out = await run_in_threadpool(_save_message, db, user, consultation_id, body)
    await manager.broadcast(consultation_id, {"type": "message", "message": out.model_dump(mode="json")})
    return out


@router.post("/consultations/{consultation_id}/messages/read", response_model=Message)
def mark_read(consultation_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = _participant_consultation(db, user, consultation_id)
    result = db.execute(
        update(ChatMessage)
        .where(ChatMessage.consultation_id == c.id, ChatMessage.sender_id != user.id, ChatMessage.is_read.is_(False))
        .values(is_read=True)
    )
    db.commit()
    return Message(message=f"{result.rowcount} ta xabar o'qilgan deb belgilandi")


@router.websocket("/ws/consultations/{consultation_id}/chat")
async def chat_socket(websocket: WebSocket, consultation_id: str, token: str = ""):
    """Connect with ?token=<access token>. Send {"content": "..."}; receive {"type": "message", "message": {...}}."""

    def authorize() -> bool:
        with SessionLocal() as db:
            user = user_from_token(db, token)
            if user is None:
                return False
            try:
                _participant_consultation(db, user, consultation_id)
            except AppError:
                return False
            return True

    if not await run_in_threadpool(authorize):
        await websocket.close(code=4401)
        return

    await websocket.accept()
    await manager.join(consultation_id, websocket)
    try:
        while True:
            raw = await websocket.receive_json()
            try:
                body = ChatMessageIn.model_validate(raw)
            except ValidationError:
                await websocket.send_json({"type": "error", "error": "Xabar noto'g'ri"})
                continue

            def persist() -> ChatMessageOut:
                with SessionLocal() as db:
                    # Re-authorize on every message: tokens expire and consultations close.
                    user = user_from_token(db, token)
                    if user is None:
                        raise AppError(401, "invalid_token", "Token muddati tugagan")
                    return _save_message(db, user, consultation_id, body)

            try:
                out = await run_in_threadpool(persist)
            except AppError as exc:
                await websocket.send_json({"type": "error", "error": exc.message, "code": exc.code})
                if exc.status_code == 401:
                    await websocket.close(code=4401)
                    return
                continue
            await manager.broadcast(consultation_id, {"type": "message", "message": out.model_dump(mode="json")})
    except WebSocketDisconnect:
        pass
    except Exception:
        log.exception("chat socket error")
    finally:
        manager.leave(consultation_id, websocket)
