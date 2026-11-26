"""Rule-based legal triage. A faithful port of src/lib/triage.ts.

Knowledge (keyword rules, statutory citations, per-category analysis) lives in
app/data/triage_data.json, which was exported from the TypeScript sources.
"""

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "triage_data.json"

_APOSTROPHES = re.compile("[‘’ʻʼ`´]")
_NON_WORD = re.compile(r"[^A-Za-z0-9_\s'\-Ѐ-ӿ]")
_SPACES = re.compile(r"\s+")
_TOKEN = re.compile(r"[a-z0-9Ѐ-ӿ]+(?:['\-][a-z0-9Ѐ-ӿ]+)*", re.IGNORECASE)

DEFAULT_CATEGORY = "civil"


@lru_cache(maxsize=1)
def knowledge() -> dict[str, Any]:
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def normalize(text: str) -> str:
    if not text:
        return ""
    text = _APOSTROPHES.sub("'", text.lower())
    text = _NON_WORD.sub(" ", text)
    return _SPACES.sub(" ", text).strip()


def tokens(text: str) -> list[str]:
    return _TOKEN.findall(normalize(text))


def classify(message: str) -> tuple[str, int]:
    if not message or not message.strip():
        return DEFAULT_CATEGORY, 0

    rules: dict[str, Any] = knowledge()["rules"]
    raw_lower = message.lower()
    normalized = normalize(message)
    token_set = set(tokens(message))

    scores = {cat: 0 for cat in rules}
    for cat, rule in rules.items():
        for phrase in rule["phrases"]:
            if phrase in normalized or phrase in raw_lower:
                scores[cat] += 10
        for tok in rule["tokens"]:
            if tok in token_set:
                scores[cat] += 3

    # Property division vs. marital disputes: real-estate markers without family markers favour "property".
    has_real_estate = any(
        m in normalized for m in ("ko'chmas", "kadastr", "ulush ajratish", "mulkni bo'lish")
    ) or "кўчмас" in raw_lower
    has_family = any(
        m in normalized for m in ("nikoh", "ajral", "ajrim", "aliment", "farzand", "vasiy")
    ) or "никоҳ" in raw_lower or "алимент" in raw_lower
    if has_real_estate and not has_family and scores.get("property", 0) > 0 and scores.get("family", 0) > 0:
        scores["family"] = max(0, scores["family"] - 10)

    best, best_score = DEFAULT_CATEGORY, 0
    for cat, score in scores.items():
        if score > best_score:
            best, best_score = cat, score
        elif score == best_score and score > 0:
            if rules[cat].get("weight", 0) > rules[best].get("weight", 0):
                best = cat
    return best, best_score


def analysis_for(category: str) -> dict[str, Any]:
    data = knowledge()
    a = data["analyses"].get(category) or data["analyses"][DEFAULT_CATEGORY]
    sources = data["citations"].get(category) or data["citations"][DEFAULT_CATEGORY]
    return {
        "content": a["content_template"],
        "sources": sources,
        "structured_sections": {
            "issue_statement": a["issue_statement"],
            "substantive_analysis": a["substantive_analysis"],
            "action_steps": a["action_steps"],
        },
    }


def triage(message: str) -> dict[str, Any]:
    category, score = classify(message)
    result = analysis_for(category)
    result.update(category=category, score=score, needs_specialist=True)
    return result
