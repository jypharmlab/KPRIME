"""상담 기록"""
from __future__ import annotations

from datetime import date
from typing import Any

from ..base import RecordContent, ServiceInputError, ServiceModule
from ..cases.service import PROBLEMS

MODES = (("visit", "방문"), ("pharmacy", "약국 내 상담"), ("phone", "전화"), ("video", "화상"))
_MODE = dict(MODES)
_PROBLEM = dict(PROBLEMS)


def _day(value: Any, label: str, errors: list[str], *, needed: bool) -> str:
    if value in (None, ""):
        if needed:
            errors.append(f"{label}을(를) 입력하세요.")
        return ""
    try:
        return date.fromisoformat(value).isoformat() if isinstance(value, str) else ""
    except ValueError:
        errors.append(f"{label}의 날짜 형식이 올바르지 않습니다.")
        return ""


class ConsultService(ServiceModule):
    id = "consult"
    title = "상담 기록"
    description = "상담 내용과 발견한 약물 관련 문제, 다음 일정"
    listed = False
    has_records = True

    def build_record(self, payload: dict[str, Any]) -> RecordContent:
        if not isinstance(payload, dict):
            raise ServiceInputError(["입력 형식이 올바르지 않습니다."])
        errors: list[str] = []
        day = _day(payload.get("date"), "상담일", errors, needed=True)
        if day and day > date.today().isoformat():
            errors.append("상담일은 오늘 이전이어야 합니다.")
        mode = payload.get("mode")
        if mode not in _MODE:
            errors.append("상담 방식을 선택하세요.")
        problems = payload.get("problems") if isinstance(payload.get("problems"), list) else []
        if any(p not in _PROBLEM for p in problems):
            errors.append("문제 유형 값이 올바르지 않습니다.")
        content = payload.get("content").strip() if isinstance(payload.get("content"), str) else ""
        if not 5 <= len(content) <= 3000:
            errors.append("상담 내용을 5–3,000자로 입력하세요.")
        plan = payload.get("plan").strip() if isinstance(payload.get("plan"), str) else ""
        if len(plan) > 1000:
            errors.append("계획은 1,000자까지 쓸 수 있습니다.")
        next_day = _day(payload.get("next_date"), "다음 상담일", errors, needed=False)
        request_id = payload.get("request_id") if isinstance(payload.get("request_id"), str) else ""
        if errors:
            raise ServiceInputError(errors)

        problems = sorted(set(problems), key=[v for v, _ in PROBLEMS].index)
        labels = [_PROBLEM[p] for p in problems]
        inputs = {
            "date": day, "mode": mode, "problems": problems, "content": content, "plan": plan,
            "next_date": next_day, "request_id": request_id[:32],
        }
        display = [
            {"id": "date", "label": "상담일", "value": day, "section": "상담", "parent": ""},
            {"id": "mode", "label": "방식", "value": _MODE[mode], "section": "상담", "parent": ""},
        ]
        excerpt = content if len(content) <= 60 else content[:60] + "…"
        return RecordContent(
            inputs=inputs,
            results={"mode_label": _MODE[mode], "problem_labels": labels},
            summary={
                "items": [], "computed": 0, "high": 0, "top_level": None, "missing": [],
                "text": f"{_MODE[mode]} · {excerpt}", "problems": labels, "date": day, "next_date": next_day,
            },
            display=display,
            engine_version="",
        )
