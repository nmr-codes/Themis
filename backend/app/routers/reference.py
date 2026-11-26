import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import LegalCategory
from app.schemas.specialists import CategoryOut

router = APIRouter(tags=["reference"])

_REFERENCE = Path(__file__).resolve().parent.parent / "data" / "reference.json"

DAYS_OF_WEEK = [
    {"id": 0, "name_uz": "Yakshanba", "name_ru": "Воскресенье"},
    {"id": 1, "name_uz": "Dushanba", "name_ru": "Понедельник"},
    {"id": 2, "name_uz": "Seshanba", "name_ru": "Вторник"},
    {"id": 3, "name_uz": "Chorshanba", "name_ru": "Среда"},
    {"id": 4, "name_uz": "Payshanba", "name_ru": "Четверг"},
    {"id": 5, "name_uz": "Juma", "name_ru": "Пятница"},
    {"id": 6, "name_uz": "Shanba", "name_ru": "Суббота"},
]


@lru_cache(maxsize=1)
def reference_data() -> dict[str, Any]:
    return json.loads(_REFERENCE.read_text(encoding="utf-8"))


def region_ids() -> set[str]:
    return {r["id"] for r in reference_data()["regions"]}


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return list(db.scalars(select(LegalCategory).order_by(LegalCategory.sort_order)))


@router.get("/regions")
def list_regions():
    return reference_data()["regions"]


@router.get("/days")
def list_days():
    """day_of_week values used by the availability endpoints (0 = Sunday)."""
    return DAYS_OF_WEEK
