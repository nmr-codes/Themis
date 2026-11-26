"""AI legal triage orchestration: OpenAI first, rule engine as the fallback (same contract as api/ai/chat)."""

import json
import logging
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.utils import utcnow
from app.models import AIConversation, AIMessage, LegalCategory, Specialist, specialist_categories
from app.services import triage as rules

log = logging.getLogger("themis.ai")

SYSTEM_PROMPT = """Siz O'zbekiston Respublikasi qonunchiligi bo'yicha sun'iy intellekt huquqiy tahlilchisisiz ("Huquqiy Yordam" / Themis platformasi).
Vazifangiz:
1. Foydalanuvchining huquqiy muammosini tahlil qilish va qisqacha tushuntirish.
2. Qaysi huquqiy sohaga tegishli ekanligini aniqlash (labor, family, civil, housing, criminal, administrative, business, property, contract, tax).
3. 2-3 ta aniq amaliy qadamni ko'rsatish. Mehnat nizolarida albatta "Mehnat kodeksiga binoan" iborasini va 161, 244-moddalarni kiriting.
4. Manbalarga (O'zbekiston Respublikasi Kodekslari: Mehnat, Fuqarolik, Oila, Uy-joy, Jinoyat, Soliq va hk) qat'iy tayanish.
5. Advokat konsultatsiyasi zarurligini baholash.

Cheklovlar:
- Siz rasmiy advokat emassiz, bu birlamchi huquqiy yo'naltirish.
- O'ylab topilgan moddalarni keltirmang, faqat O'zbekiston Respublikasi amaldagi qonunlariga (Lex.uz) asoslaning.
- Javobni FAQAT quyidagi JSON formatida qaytaring:
{
  "content": "Javob matni (O'zbek tilida, professional yuridik uslubda, paragraflar bilan)",
  "category": "labor | family | civil | housing | criminal | administrative | business | property | contract | tax",
  "sources": [{"title": "O'zbekiston Respublikasi Yangi Mehnat Kodeksi", "article": "161, 244-moddalar", "url": "https://lex.uz/docs/6257288"}],
  "needs_specialist": true
}"""

CATEGORY_IDS = {
    "labor", "family", "civil", "housing", "criminal", "administrative", "business", "property", "contract", "tax",
}


def _clean_history(history: list[dict[str, Any]]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for h in history[-10:]:
        role, content = h.get("role"), h.get("content")
        if role in ("user", "assistant") and isinstance(content, str) and content.strip():
            out.append({"role": role, "content": content[:4000]})
    return out


def _call_openai(message: str, history: list[dict[str, str]]) -> dict[str, Any] | None:
    s = get_settings()
    payload = {
        "model": s.openai_model,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}, *history, {"role": "user", "content": message}],
        "response_format": {"type": "json_object"},
        "temperature": 0.3,
    }
    try:
        r = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            json=payload,
            headers={"Authorization": f"Bearer {s.openai_api_key}"},
            timeout=s.openai_timeout_seconds,
        )
        r.raise_for_status()
        parsed = json.loads(r.json()["choices"][0]["message"]["content"])
    except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError) as exc:
        log.warning("OpenAI call failed, using rule engine: %s", type(exc).__name__)
        return None

    content, category = parsed.get("content"), parsed.get("category")
    if not isinstance(content, str) or not content.strip() or category not in CATEGORY_IDS:
        return None
    sources = [
        {k: src.get(k) for k in ("title", "article", "url", "quote") if isinstance(src.get(k), str)}
        for src in (parsed.get("sources") or [])
        if isinstance(src, dict) and isinstance(src.get("title"), str)
    ]
    return {
        "content": content.strip(),
        "category": category,
        "sources": sources or rules.knowledge()["citations"].get(category, []),
        "needs_specialist": parsed.get("needs_specialist") is not False,
        "structured_sections": None,
    }


def analyze(message: str, history: list[dict[str, Any]]) -> tuple[dict[str, Any], str]:
    """Return (analysis, engine) where engine is 'openai' or 'rules'."""
    if get_settings().openai_enabled:
        result = _call_openai(message, _clean_history(history))
        if result is not None:
            return result, "openai"
    return rules.triage(message), "rules"


def recommend_specialists(db: Session, category: str, region: str | None, limit: int = 3) -> list[dict[str, Any]]:
    """Approved specialists in the category (falling back to any approved), ranked region > online > rating."""
    base = select(Specialist).where(Specialist.verification_status == "approved")
    in_category = base.join(specialist_categories, specialist_categories.c.specialist_id == Specialist.id).where(
        specialist_categories.c.category_id == category
    )
    pool = list(db.scalars(in_category).unique()) or list(db.scalars(base).unique())
    pool.sort(key=lambda s: (s.region != region if region else False, not s.is_online, -s.rating_avg))

    out = []
    for s in pool[:limit]:
        active = [sv.price for sv in s.services if sv.is_active]
        out.append(
            {
                "id": s.id,
                "full_name": s.full_name,
                "avatar_url": s.avatar_url,
                "region": s.region,
                "is_online": s.is_online,
                "rating_avg": s.rating_avg,
                "rating_count": s.rating_count,
                "experience_years": s.experience_years,
                "license_number": s.license_number,
                "categories": [c.id for c in s.categories],
                "min_price": min(active) if active else None,
            }
        )
    return out


def persist_exchange(
    db: Session,
    user_id: str,
    conversation_id: str | None,
    message: str,
    analysis: dict[str, Any],
    specialist_ids: list[str],
) -> AIConversation:
    conv = db.get(AIConversation, conversation_id) if conversation_id else None
    if conv is not None and conv.user_id != user_id:
        conv = None
    if conv is None:
        conv = AIConversation(user_id=user_id, title=message.strip()[:80], legal_category_id=analysis["category"])
        db.add(conv)
        db.flush()
    else:
        conv.legal_category_id = analysis["category"]
        conv.updated_at = utcnow()
    db.add(AIMessage(conversation_id=conv.id, role="user", content=message))
    db.add(
        AIMessage(
            conversation_id=conv.id,
            role="assistant",
            content=analysis["content"],
            sources=analysis["sources"],
            recommended_specialists=specialist_ids,
        )
    )
    return conv


def category_exists(db: Session, category_id: str) -> bool:
    return db.get(LegalCategory, category_id) is not None
