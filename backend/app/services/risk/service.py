"""위해 예측 서비스"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from functools import lru_cache
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from ... import ratelimit
from ...platform.deps import Auth, visitor
from ..base import RecordContent, ServiceInputError, ServiceModule
from . import drugs
from .fields import FIELD_LIST, FIELDS, IMPLICATIONS, SECTIONS, clean
from .models import MODELS

router = APIRouter(prefix="/api/risk", tags=["위해 예측"])


class PredictRequest(BaseModel):
    patient: dict[str, Any]


@lru_cache
def catalog() -> dict[str, Any]:
    return {
        "sections": [{"id": s, "title": t, "help": h} for s, t, h in SECTIONS],
        "fields": [
            {**asdict(f), "options": [{"value": v, "label": l} for v, l in f.options]} for f in FIELD_LIST
        ],
        "implications": [list(pair) for pair in IMPLICATIONS],
        "models": [m.describe() for m in MODELS],
    }


@lru_cache
def engine_version() -> str:
    text = json.dumps(catalog(), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def run_models(patient: dict[str, Any]) -> list[dict[str, Any]]:
    return [m.run(patient).to_dict() for m in MODELS]


@router.get("/catalog")
def get_catalog(_: Auth | None = Depends(visitor)) -> dict[str, Any]:
    return {**catalog(), "engine_version": engine_version()}


@router.get("/drugs")
def get_drugs(_: Auth | None = Depends(visitor)) -> dict[str, Any]:
    return drugs.catalog()


@router.post("/predict")
def predict(req: PredictRequest, request: Request, auth: Auth | None = Depends(visitor)) -> dict[str, Any]:
    if auth is None:
        ratelimit.limit(request, "predict", times=120, seconds=60)
    patient, errors = clean(req.patient)
    if errors:
        raise HTTPException(status_code=422, detail=errors)
    return {"results": run_models(patient)}


def _display(patient: dict[str, Any]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for f in FIELD_LIST:
        value = patient.get(f.id)
        if value is None or value is False or value == "none":
            continue
        if f.type == "bool":
            text = "해당"
        elif f.type == "enum":
            text = dict(f.options).get(value, str(value))
        else:
            text = f"{value:g}{f.unit}"
        section = next((t for s, t, _ in SECTIONS if s == f.section), "")
        parent = FIELDS[f.parent].label if f.parent else ""
        rows.append({"id": f.id, "label": f.label, "value": text, "section": section, "parent": parent})
    return rows


def _value_text(model: Any, result: dict[str, Any]) -> str:
    if model.output == "score":
        return f"{result['score']:g}점"
    p = result.get("probability")
    return "" if p is None else f"{p * 100:.1f}%"


class RiskService(ServiceModule):
    id = "risk"
    title = "위해 예측"
    description = "병력·사용 약물 기반 약물 위해 위험 계산, 환자 기록 저장"
    path = "/risk"
    router = router
    has_records = True

    def build_record(self, payload: dict[str, Any]) -> RecordContent:
        if not isinstance(payload, dict):
            raise ServiceInputError(["입력 형식이 올바르지 않습니다."])
        patient, errors = clean(payload)
        if errors:
            raise ServiceInputError(errors)
        if "age" not in patient or "sex" not in patient:
            raise ServiceInputError(["나이와 성별을 입력해야 저장할 수 있습니다."])

        results = run_models(patient)
        by_id = {m.id: m for m in MODELS}
        applied = [r for r in results if r["status"] == "ok"]
        if not applied:
            raise ServiceInputError(["계산된 모델이 없어 저장할 내용이 없습니다. 입력을 확인하세요."])

        order = {"high": 0, "intermediate": 1, "low": 2, None: 3}
        items = sorted(
            (
                {
                    "id": r["id"],
                    "title": by_id[r["id"]].title,
                    "value": _value_text(by_id[r["id"]], r),
                    "level": r["risk_level"],
                    "label": r["risk_label"],
                }
                for r in applied
            ),
            key=lambda item: order[item["level"]],
        )
        levels = [item["level"] for item in items]
        summary = {
            "items": items,
            "computed": len(items),
            "high": levels.count("high"),
            "top_level": next((lv for lv in ("high", "intermediate", "low") if lv in levels), None),
            "missing": [by_id[r["id"]].title for r in results if r["status"] == "missing_input"],
        }
        shown = {r["id"] for r in results if r["status"] in ("ok", "missing_input")}
        return RecordContent(
            inputs=patient,
            results={"results": results, "models": [m.describe() for m in MODELS if m.id in shown]},
            summary=summary,
            display=_display(patient),
            engine_version=engine_version(),
        )
