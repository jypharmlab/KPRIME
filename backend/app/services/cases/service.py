"""통합약물관리 사례 등록과 공유"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, or_, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from ...db import Base, get_db, iso, utcnow
from ...platform import audit
from ...platform.deps import Auth, active_user, visitor
from ...platform.models import Organization, User, new_id
from ..base import ServiceModule

SETTINGS = (("inpatient", "입원"), ("outpatient", "외래"), ("pharmacy", "지역 약국"), ("home", "방문"), ("facility", "요양시설"))
AGE_BANDS = (("u40", "40세 미만"), ("40s", "40대"), ("50s", "50대"), ("60s", "60대"), ("70s", "70대"), ("80p", "80세 이상"))
PROBLEMS = (
    ("dup", "중복 투여"),
    ("ddi", "약물 상호작용"),
    ("dose", "용량·용법"),
    ("adr", "이상반응"),
    ("adherence", "복약 순응"),
    ("unnecessary", "불필요한 약물"),
    ("untreated", "치료 누락"),
    ("pim", "노인 주의 약물"),
    ("renal", "신기능에 따른 조절"),
    ("other", "기타"),
)
SCOPES = (("public", "누구나"), ("members", "회원"), ("org", "기관 내"))
CHANGES = (("keep", "유지"), ("stop", "중단"), ("reduce", "감량"), ("increase", "증량"), ("switch", "변경"),
           ("add", "추가"), ("method", "용법 조정"))
_LABEL = {"setting": dict(SETTINGS), "age": dict(AGE_BANDS), "problem": dict(PROBLEMS), "scope": dict(SCOPES),
          "change": dict(CHANGES)}
_IDENTIFIERS = re.compile(r"\d{6}\s*-\s*[1-8]\d{6}|01[016789][-\s.]?\d{3,4}[-\s.]?\d{4}")
_TEXT_FIELDS = (("situation", "상황", 2000, True), ("assessment", "평가", 2000, False), ("intervention", "중재", 2000, True),
                ("outcome", "결과", 2000, False), ("lesson", "배운 점", 1000, False))
_TABLES = (
    ("meds", "약물 변화", 30, (("name", 60, True), ("before", 60, False), ("after", 60, False))),
    ("labs", "검사·지표", 10, (("name", 40, True), ("before", 40, False), ("after", 40, False))),
    ("course", "경과", 12, (("when", 20, True), ("text", 300, True))),
)


class CaseReport(Base):
    __tablename__ = "case_reports"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    author_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(120))
    setting: Mapped[str] = mapped_column(String(20))
    age_band: Mapped[str] = mapped_column(String(10))
    sex: Mapped[str] = mapped_column(String(1))
    problems: Mapped[list[Any]] = mapped_column(JSON)
    situation: Mapped[str] = mapped_column(Text)
    intervention: Mapped[str] = mapped_column(Text)
    outcome: Mapped[str] = mapped_column(Text, default="")
    lesson: Mapped[str] = mapped_column(Text, default="")
    assessment: Mapped[str | None] = mapped_column(Text, default="")
    conditions: Mapped[list[Any] | None] = mapped_column(JSON, default=list)
    meds: Mapped[list[Any] | None] = mapped_column(JSON, default=list)
    labs: Mapped[list[Any] | None] = mapped_column(JSON, default=list)
    course: Mapped[list[Any] | None] = mapped_column(JSON, default=list)
    scope: Mapped[str] = mapped_column(String(10), default="members", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)


router = APIRouter(prefix="/api/cases", tags=["사례"])


class CaseBody(BaseModel):
    title: Any = None
    setting: Any = None
    age_band: Any = None
    sex: Any = None
    problems: Any = None
    situation: Any = None
    assessment: Any = ""
    intervention: Any = None
    outcome: Any = ""
    lesson: Any = ""
    conditions: Any = None
    meds: Any = None
    labs: Any = None
    course: Any = None
    scope: Any = "members"
    deidentified: Any = None


def _table(
    rows: Any, label: str, limit: int, columns: tuple[tuple[str, int, bool], ...], errors: list[str], choice: str = ""
) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        cells = {key: (row.get(key).strip() if isinstance(row.get(key), str) else "") for key, _, _ in columns}
        if not any(cells.values()):
            continue
        if any((needed and not cells[key]) or len(cells[key]) > size for key, size, needed in columns):
            errors.append(f"{label}의 줄마다 첫 칸을 채우고, 칸마다 정해진 길이 안에서 적으세요.")
            return cleaned
        if choice:
            cells[choice] = row.get(choice)
        cleaned.append(cells)
    if len(cleaned) > limit:
        errors.append(f"{label}은(는) {limit}줄까지 적을 수 있습니다.")
    return cleaned


def _clean(body: CaseBody) -> dict[str, Any]:
    errors: list[str] = []
    values: dict[str, Any] = {}
    title = body.title.strip() if isinstance(body.title, str) else ""
    if not 4 <= len(title) <= 120:
        errors.append("제목은 4–120자로 입력하세요.")
    values["title"] = title
    for key, group, message in (("setting", "setting", "장소를 선택하세요."), ("age_band", "age", "연령대를 선택하세요.")):
        value = getattr(body, key)
        if value not in _LABEL[group]:
            errors.append(message)
        values[key] = value
    if body.sex not in ("M", "F"):
        errors.append("성별을 선택하세요.")
    values["sex"] = body.sex
    problems = body.problems if isinstance(body.problems, list) else []
    if not problems or any(p not in _LABEL["problem"] for p in problems):
        errors.append("약물 관련 문제 유형을 하나 이상 선택하세요.")
    values["problems"] = sorted(set(problems), key=[v for v, _ in PROBLEMS].index) if not errors else problems
    for key, label, limit, needed in _TEXT_FIELDS:
        text = getattr(body, key)
        text = text.strip() if isinstance(text, str) else ""
        if needed and len(text) < 10:
            errors.append(f"{label}을(를) 10자 이상 입력하세요.")
        elif len(text) > limit:
            errors.append(f"{label}은(는) {limit}자까지 쓸 수 있습니다.")
        values[key] = text
    conditions = [c.strip() for c in body.conditions if isinstance(c, str) and c.strip()] if isinstance(body.conditions, list) else []
    if len(conditions) > 12 or any(len(c) > 40 for c in conditions):
        errors.append("진단·병력은 12개까지, 하나에 40자까지 적을 수 있습니다.")
    values["conditions"] = conditions
    for key, label, limit, columns in _TABLES:
        values[key] = _table(getattr(body, key), label, limit, columns, errors, choice="change" if key == "meds" else "")
    if any(not isinstance(row["change"], str) or row["change"] not in _LABEL["change"] for row in values["meds"]):
        errors.append("약물 변화의 줄마다 구분(유지, 중단, 감량 등)을 선택하세요.")
    written = [str(values.get(k, "")) for k in ("title", "situation", "assessment", "intervention", "outcome", "lesson")]
    written += conditions + [str(cell) for key, *_ in _TABLES for row in values[key] for cell in row.values()]
    if _IDENTIFIERS.search(" ".join(written)):
        errors.append("주민등록번호나 전화번호로 보이는 숫자가 들어 있습니다. 지운 뒤 저장하세요.")
    if body.scope not in _LABEL["scope"]:
        errors.append("공개 범위를 선택하세요.")
    values["scope"] = body.scope
    if body.deidentified is not True:
        errors.append("환자를 알아볼 수 있는 정보가 없는지 확인하고 표시하세요.")
    if errors:
        raise HTTPException(status_code=422, detail=errors)
    return values


def _authors(db: Session, rows: list[CaseReport]) -> dict[str, tuple[str, str]]:
    ids = {r.author_id for r in rows}
    if not ids:
        return {}
    found = db.execute(
        select(User.id, User.display_name, Organization.name).join(Organization, User.org_id == Organization.id).where(User.id.in_(ids))
    ).all()
    return {uid: (name, org) for uid, name, org in found}


def _brief(item: CaseReport, authors: dict[str, tuple[str, str]], auth: Auth | None) -> dict[str, Any]:
    name, org = authors.get(item.author_id, ("", ""))
    return {
        "id": item.id,
        "title": item.title,
        "setting": item.setting,
        "setting_label": _LABEL["setting"].get(item.setting, ""),
        "age_band": item.age_band,
        "age_label": _LABEL["age"].get(item.age_band, ""),
        "sex": item.sex,
        "problems": item.problems,
        "problem_labels": [_LABEL["problem"].get(p, p) for p in item.problems],
        "scope": item.scope,
        "scope_label": _LABEL["scope"].get(item.scope, ""),
        "med_before": sum(m.get("change") != "add" for m in item.meds) if item.meds else None,
        "med_after": sum(m.get("change") != "stop" for m in item.meds) if item.meds else None,
        "author": name if auth is not None else "",
        "org": org,
        "created_at": iso(item.created_at),
        "updated_at": iso(item.updated_at),
        "can_edit": auth is not None
        and (item.author_id == auth.user.id or (item.org_id == auth.org_id and auth.user.role in ("admin", "manager"))),
    }


def _visible(auth: Auth | None):
    if auth is None:
        return (CaseReport.deleted_at.is_(None)) & (CaseReport.scope == "public")
    return (CaseReport.deleted_at.is_(None)) & or_(CaseReport.scope.in_(("public", "members")), CaseReport.org_id == auth.org_id)


def _get(db: Session, auth: Auth | None, case_id: str) -> CaseReport:
    item = db.scalar(select(CaseReport).where(CaseReport.id == case_id, _visible(auth)))
    if item is None:
        raise HTTPException(status_code=404, detail=["사례를 찾을 수 없습니다."])
    return item


def public_briefs(db: Session, limit: int) -> list[dict[str, Any]]:
    rows = list(db.scalars(select(CaseReport).where(_visible(None)).order_by(CaseReport.created_at.desc()).limit(limit)))
    authors = _authors(db, rows)
    return [_brief(r, authors, None) for r in rows]


@router.get("/options")
def options(_: Auth | None = Depends(visitor)) -> dict[str, Any]:
    groups = {"settings": SETTINGS, "age_bands": AGE_BANDS, "problems": PROBLEMS, "scopes": SCOPES, "changes": CHANGES}
    return {key: [{"value": value, "label": label} for value, label in items] for key, items in groups.items()}


@router.get("")
def list_cases(
    problem: str = "", setting: str = "", q: str = "", mine: bool = False,
    auth: Auth | None = Depends(visitor), db: Session = Depends(get_db),
) -> dict[str, Any]:
    query = select(CaseReport).where(_visible(auth))
    if setting:
        query = query.where(CaseReport.setting == setting)
    if mine and auth is not None:
        query = query.where(CaseReport.author_id == auth.user.id)
    rows = list(db.scalars(query.order_by(CaseReport.created_at.desc()).limit(300)))
    if problem:
        rows = [r for r in rows if problem in r.problems]
    word = q.strip().lower()
    if word:
        rows = [r for r in rows
                if word in f"{r.title} {r.situation} {r.intervention} {' '.join(m.get('name', '') for m in r.meds or [])}".lower()]
    authors = _authors(db, rows)
    return {"cases": [_brief(r, authors, auth) for r in rows]}


@router.post("", status_code=201)
def create_case(body: CaseBody, request: Request, auth: Auth = Depends(active_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    item = CaseReport(org_id=auth.org_id, author_id=auth.user.id, **_clean(body))
    db.add(item)
    db.flush()
    audit.log(db, request, "case.create", user=auth.user, target_type="case", target_id=item.id, detail={"scope": item.scope})
    db.commit()
    return _brief(item, _authors(db, [item]), auth)


@router.get("/{case_id}")
def get_case(case_id: str, auth: Auth | None = Depends(visitor), db: Session = Depends(get_db)) -> dict[str, Any]:
    item = _get(db, auth, case_id)
    return {
        **_brief(item, _authors(db, [item]), auth),
        "situation": item.situation, "assessment": item.assessment or "", "intervention": item.intervention,
        "outcome": item.outcome, "lesson": item.lesson,
        "conditions": item.conditions or [],
        "meds": [{**m, "change_label": _LABEL["change"].get(m.get("change"), "")} for m in item.meds or []],
        "labs": item.labs or [],
        "course": item.course or [],
    }


def _editable(db: Session, auth: Auth, case_id: str) -> CaseReport:
    item = _get(db, auth, case_id)
    if not _brief(item, {}, auth)["can_edit"]:
        raise HTTPException(status_code=403, detail=["작성자만 고치거나 지울 수 있습니다."])
    return item


@router.patch("/{case_id}")
def update_case(
    case_id: str, body: CaseBody, request: Request, auth: Auth = Depends(active_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    item = _editable(db, auth, case_id)
    for key, value in _clean(body).items():
        setattr(item, key, value)
    audit.log(db, request, "case.update", user=auth.user, target_type="case", target_id=item.id)
    db.commit()
    return _brief(item, _authors(db, [item]), auth)


@router.delete("/{case_id}")
def delete_case(case_id: str, request: Request, auth: Auth = Depends(active_user), db: Session = Depends(get_db)) -> dict[str, bool]:
    item = _editable(db, auth, case_id)
    item.deleted_at = utcnow()
    audit.log(db, request, "case.delete", user=auth.user, target_type="case", target_id=item.id)
    db.commit()
    return {"ok": True}


class CasesService(ServiceModule):
    id = "cases"
    title = "사례"
    description = "통합약물관리 사례 등록, 공유"
    path = "/cases"
    router = router
