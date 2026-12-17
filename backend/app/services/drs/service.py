"""약물 위해 점수 서비스"""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from ... import params, ratelimit
from ...platform.deps import Auth, visitor
from ..base import ServiceModule
from . import engine

router = APIRouter(prefix="/api/drs", tags=["약물 위해 점수"])
MAX_MEDS = 80
ROUTE_WORDS = {
    "inj": ["주사", "주)", "앰플", "바이알", "프리필드", "시린지", "inj", "amp", "vial", " iv", " im ", " sc "],
    "topical": ["점안", "안약", "안연고", "연고", "크림", "겔", "로션", "외용", "점이", "점비", "비강", "가글", "질정", "좌제", "oint", "cream", "gel"],
}


class MedIn(BaseModel):
    keys: Any = None
    route: Any = "oral"
    daily_mg: Any = None
    label: Any = ""


class ScoreRequest(BaseModel):
    age: Any = None
    sex: Any = None
    egfr: Any = None
    hypona_history: Any = None
    meds: Any = None


def _number(value: Any, low: float, high: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        return None
    return float(value)


def _clean(body: ScoreRequest) -> engine.Profile:
    errors: list[str] = []
    age = _number(body.age, 0, 120)
    if age is None or age != int(age):
        errors.append("나이를 0–120 사이의 정수로 입력하세요.")
    if body.sex not in ("M", "F"):
        errors.append("성별을 선택하세요.")
    egfr = None
    if body.egfr is not None:
        egfr = _number(body.egfr, 0, 300)
        if egfr is None:
            errors.append("eGFR을 0–300 사이의 숫자로 입력하세요.")
    if body.hypona_history not in (None, True, False):
        errors.append("저나트륨혈증 과거력은 있음, 없음, 모름 중 하나여야 합니다.")
    meds: list[engine.Med] = []
    rows = body.meds if isinstance(body.meds, list) else None
    if rows is None or len(rows) > MAX_MEDS:
        errors.append(f"약 목록은 {MAX_MEDS}줄까지 보낼 수 있습니다.")
        rows = []
    for row in rows:
        if not isinstance(row, dict):
            errors.append("약 목록의 형식이 올바르지 않습니다.")
            break
        keys = row.get("keys")
        route = row.get("route", "oral")
        daily = row.get("daily_mg")
        if (not isinstance(keys, list) or not 1 <= len(keys) <= 12 or any(not isinstance(k, str) or len(k) > 80 for k in keys)
                or route not in engine.ROUTE_LABEL or (daily is not None and (_number(daily, 0, 1_000_000) in (None, 0.0)))):
            errors.append("약 목록의 형식이 올바르지 않습니다.")
            break
        label = row.get("label") if isinstance(row.get("label"), str) else ""
        meds.append(engine.Med(keys, route, float(daily) if daily is not None else None, label[:80]))
    if errors:
        raise HTTPException(status_code=422, detail=errors)
    return engine.Profile(int(age), body.sex, egfr, body.hypona_history, meds)


@lru_cache
def _book() -> dict[str, Any]:
    data = engine.names()
    return {
        "ingredients": [{"key": key, "label": item["label"], "terms": item["terms"]} for key, item in data["ingredients"].items()],
        "masks": data["masks"],
        "route_words": ROUTE_WORDS,
        "min_age": engine.MIN_AGE,
    }


@router.get("/ingredients")
def ingredients(_: Auth | None = Depends(visitor)) -> dict[str, Any]:
    return _book()


@router.post("/score")
def score(body: ScoreRequest, request: Request, auth: Auth | None = Depends(visitor)) -> dict[str, Any]:
    if auth is None:
        ratelimit.limit(request, "drs", times=120, seconds=60)
    profile = _clean(body)
    if not engine.available():
        return {"eligible": False, "reason": params.MISSING}
    if profile.age < engine.MIN_AGE:
        return {"eligible": False, "reason": f"{engine.MIN_AGE}세 이상에서 만든 점수입니다."}
    return {"eligible": True, **engine.score(profile)}


class DrsService(ServiceModule):
    id = "drs"
    title = "약물 위해 점수"
    description = "복용 약물만으로 위해별 약물위험점수 계산"
    path = "/risk/drugs"
    router = router
    listed = False
