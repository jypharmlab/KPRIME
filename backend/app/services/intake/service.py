"""통합약물관리 신청과 담당"""
from __future__ import annotations

import re
import secrets
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ... import ratelimit
from ...config import get_settings
from ...db import get_db, iso, utcnow
from ...platform import audit
from ...platform.deps import Auth, active_user, visitor
from ...platform.models import Organization
from ...platform.models import Patient, User
from ...security import decrypt, encrypt, lookup_hash
from ..base import ServiceModule
from .models import AGE_BANDS, APPLICANTS, MED_BANDS, REASONS, STATUSES, CareRequest
from .regions import BY_ID, SIDO, valid

router = APIRouter(prefix="/api/intake", tags=["통합약물관리 신청"])

_LABEL = {group: dict(items) for group, items in (
    ("applicant", APPLICANTS), ("age", AGE_BANDS), ("med", MED_BANDS), ("reason", REASONS), ("status", STATUSES),
)}
_RECEIPT_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class ApplyBody(BaseModel):
    name: Any = None
    phone: Any = None
    sido: Any = None
    sigungu: Any = None
    applicant: Any = None
    sex: Any = None
    age_band: Any = None
    med_band: Any = None
    reasons: Any = None
    note: Any = ""
    consent: Any = None
    website: Any = ""


class TrackBody(BaseModel):
    name: Any = None
    phone: Any = None
    receipt: Any = None


class NoteBody(BaseModel):
    note: str = ""


class LinkBody(BaseModel):
    patient_id: str


def _pairs(items) -> list[dict[str, str]]:
    return [{"value": value, "label": label} for value, label in items]


def _options() -> dict[str, Any]:
    return {
        "regions": [
            {"id": s.id, "name": s.name, "short": s.short, "sigungu": list(s.sigungu)} for s in SIDO
        ],
        "applicants": _pairs(APPLICANTS),
        "age_bands": _pairs(AGE_BANDS),
        "med_bands": _pairs(MED_BANDS),
        "reasons": _pairs(REASONS),
    }


@router.get("/options")
def options() -> dict[str, Any]:
    return {**_options(), "open": get_settings().public_apply}


def _phone(value: Any) -> str | None:
    digits = re.sub(r"\D", "", value) if isinstance(value, str) else ""
    return digits if re.fullmatch(r"0\d{8,10}", digits) else None


@router.post("/apply", status_code=201)
def apply(body: ApplyBody, request: Request, db: Session = Depends(get_db)) -> dict[str, str]:
    if not get_settings().public_apply:
        raise HTTPException(status_code=403, detail=["지금은 신청을 받지 않습니다."])
    ratelimit.limit(request, "apply", times=5, seconds=600)
    if body.website:
        return {"receipt": "".join(secrets.choice(_RECEIPT_CHARS) for _ in range(8))}

    errors: list[str] = []
    name = body.name.strip() if isinstance(body.name, str) else ""
    if not 2 <= len(name) <= 20 or re.search(r"\d", name):
        errors.append("이름을 확인하세요.")
    phone = _phone(body.phone)
    if phone is None:
        errors.append("연락처를 확인하세요.")
    if not valid(body.sido, body.sigungu):
        errors.append("사는 지역을 선택하세요.")
    for value, group, message in (
        (body.applicant, "applicant", "신청하는 분을 선택하세요."),
        (body.age_band, "age", "연령대를 선택하세요."),
        (body.med_band, "med", "복용 중인 약 개수를 선택하세요."),
    ):
        if value not in _LABEL[group]:
            errors.append(message)
    if body.sex not in ("M", "F"):
        errors.append("성별을 선택하세요.")
    reasons = body.reasons if isinstance(body.reasons, list) else []
    if not reasons or any(r not in _LABEL["reason"] for r in reasons):
        errors.append("신청 사유를 하나 이상 선택하세요.")
    note = body.note.strip() if isinstance(body.note, str) else ""
    if len(note) > 300:
        errors.append("남기실 말은 300자까지 쓸 수 있습니다.")
    if body.consent is not True:
        errors.append("개인정보 수집·이용에 동의해야 신청할 수 있습니다.")
    if errors:
        raise HTTPException(status_code=422, detail=errors)

    phone_hash = lookup_hash("care-request", phone)
    duplicate = db.scalar(
        select(CareRequest.id).where(CareRequest.phone_hash == phone_hash, CareRequest.status.in_(("open", "assigned")))
    )
    if duplicate:
        raise HTTPException(status_code=409, detail=["같은 연락처로 접수된 신청이 진행 중입니다."])

    item = CareRequest(
        receipt="".join(secrets.choice(_RECEIPT_CHARS) for _ in range(8)),
        sido=body.sido, sigungu=body.sigungu, name_enc=encrypt(name), phone_enc=encrypt(phone), phone_hash=phone_hash,
        applicant=body.applicant, sex=body.sex, age_band=body.age_band, med_band=body.med_band,
        reasons=sorted(set(reasons), key=[v for v, _ in REASONS].index), note=note,
    )
    db.add(item)
    db.flush()
    audit.log(db, request, "request.apply", target_type="request", target_id=item.id, detail={"sido": item.sido})
    db.commit()
    return {"receipt": item.receipt}


def _public(item: CareRequest) -> dict[str, Any]:
    return {
        "id": item.id,
        "sido": item.sido,
        "sido_name": BY_ID[item.sido].name if item.sido in BY_ID else item.sido,
        "sigungu": item.sigungu,
        "applicant": _LABEL["applicant"].get(item.applicant, ""),
        "sex": item.sex,
        "age_band": _LABEL["age"].get(item.age_band, ""),
        "med_band": _LABEL["med"].get(item.med_band, ""),
        "reasons": [_LABEL["reason"].get(r, r) for r in item.reasons],
        "status": item.status,
        "status_label": _LABEL["status"].get(item.status, item.status),
        "created_at": iso(item.created_at),
    }


def _full(item: CareRequest, db: Session) -> dict[str, Any]:
    assignee = db.get(User, item.assigned_to) if item.assigned_to else None
    return {
        **_public(item),
        "receipt": item.receipt,
        "name": decrypt(item.name_enc),
        "phone": decrypt(item.phone_enc),
        "note": item.note,
        "assigned_to": assignee.display_name if assignee else "",
        "assigned_at": iso(item.assigned_at),
        "closed_at": iso(item.closed_at),
        "close_note": item.close_note,
        "patient_id": item.patient_id,
    }


def region_counts(db: Session) -> list[dict[str, Any]]:
    by_sido: dict[str, dict[str, int]] = {}
    for sido, status, n in db.execute(
        select(CareRequest.sido, CareRequest.status, func.count()).group_by(CareRequest.sido, CareRequest.status)
    ):
        by_sido.setdefault(sido, {})[status] = n
    waiting: dict[str, dict[str, int]] = {}
    for sido, sigungu, n in db.execute(
        select(CareRequest.sido, CareRequest.sigungu, func.count())
        .where(CareRequest.status == "open")
        .group_by(CareRequest.sido, CareRequest.sigungu)
    ):
        waiting.setdefault(sido, {})[sigungu] = n
    regions = []
    for s in SIDO:
        counts = by_sido.get(s.id, {})
        local = waiting.get(s.id, {})
        regions.append({
            "id": s.id, "name": s.name, "short": s.short,
            "open": counts.get("open", 0), "assigned": counts.get("assigned", 0), "done": counts.get("done", 0),
            "sigungu": sorted(({"name": k, "open": v} for k, v in local.items()), key=lambda r: (-r["open"], r["name"])),
        })
    return regions


@router.get("/regions")
def public_regions(_: Auth | None = Depends(visitor), db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"regions": region_counts(db)}


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", text).casefold()


def _same_name(a: str, b: str) -> bool:
    return _squash(a) == _squash(b)


def _find(db: Session, body: TrackBody) -> list[CareRequest]:
    name = body.name.strip() if isinstance(body.name, str) else ""
    phone = _phone(body.phone)
    found: list[CareRequest] = []
    if name and phone:
        rows = db.scalars(
            select(CareRequest)
            .where(CareRequest.phone_hash == lookup_hash("care-request", phone))
            .order_by(CareRequest.created_at.desc())
            .limit(20)
        )
        found = [r for r in rows if _same_name(decrypt(r.name_enc), name)]
    if not found:
        raise HTTPException(status_code=404, detail=["이름 또는 연락처가 일치하는 신청이 없습니다."])
    return found


def _progress(item: CareRequest, db: Session) -> dict[str, Any]:
    org = db.get(Organization, item.assigned_org) if item.assigned_org else None
    return {
        "receipt": item.receipt,
        "status": item.status,
        "status_label": _LABEL["status"].get(item.status, item.status),
        "region": f"{BY_ID[item.sido].name} {item.sigungu}" if item.sido in BY_ID else item.sigungu,
        "created_at": iso(item.created_at),
        "assigned_at": iso(item.assigned_at),
        "assigned_org": org.name if org and item.status in ("assigned", "done") else "",
        "closed_at": iso(item.closed_at),
        "can_cancel": item.status in ("open", "assigned"),
    }


@router.post("/track")
def track(body: TrackBody, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    ratelimit.limit(request, "track", times=10, seconds=600)
    return {"requests": [_progress(item, db) for item in _find(db, body)]}


@router.post("/cancel")
def cancel(body: TrackBody, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    ratelimit.limit(request, "track", times=10, seconds=600)
    receipt = body.receipt if isinstance(body.receipt, str) else ""
    item = next((r for r in _find(db, body) if r.receipt == receipt), None)
    if item is None:
        raise HTTPException(status_code=404, detail=["취소할 신청을 찾을 수 없습니다."])
    if item.status not in ("open", "assigned"):
        raise HTTPException(status_code=409, detail=["이미 완료되었거나 취소된 신청입니다."])
    item.status, item.closed_at, item.close_note = "cancelled", utcnow(), "신청인 취소"
    audit.log(db, request, "request.cancel", target_type="request", target_id=item.id, org_id=item.assigned_org)
    db.commit()
    return _progress(item, db)


@router.get("/overview")
def overview(auth: Auth = Depends(active_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    regions = region_counts(db)
    mine = db.scalar(
        select(func.count()).select_from(CareRequest)
        .where(CareRequest.assigned_org == auth.org_id, CareRequest.status == "assigned")
    )
    return {
        "totals": {key: sum(r[key] for r in regions) for key in ("open", "assigned", "done")},
        "mine": mine or 0,
        "regions": regions,
    }


@router.get("/requests")
def waiting_list(
    sido: str, sigungu: str = "", auth: Auth = Depends(active_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    if sido not in BY_ID:
        raise HTTPException(status_code=404, detail=["없는 지역입니다."])
    query = select(CareRequest).where(CareRequest.sido == sido, CareRequest.status == "open")
    if sigungu:
        query = query.where(CareRequest.sigungu == sigungu)
    rows = db.scalars(query.order_by(CareRequest.created_at).limit(200)).all()
    return {"requests": [_public(r) for r in rows]}


@router.get("/mine")
def mine(request: Request, auth: Auth = Depends(active_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.scalars(
        select(CareRequest)
        .where(CareRequest.assigned_org == auth.org_id, CareRequest.status.in_(("assigned", "done", "cancelled")))
        .order_by(CareRequest.status, CareRequest.assigned_at.desc())
        .limit(200)
    ).all()
    audit.log(db, request, "request.list", user=auth.user, detail={"count": len(rows)})
    db.commit()
    return {"requests": [_full(r, db) for r in rows]}


def _mine(db: Session, auth: Auth, request_id: str) -> CareRequest:
    item = db.get(CareRequest, request_id)
    if item is None or item.assigned_org != auth.org_id:
        raise HTTPException(status_code=404, detail=["신청을 찾을 수 없습니다."])
    return item


@router.get("/requests/{request_id}")
def detail(request_id: str, request: Request, auth: Auth = Depends(active_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    item = db.get(CareRequest, request_id)
    if item is None:
        raise HTTPException(status_code=404, detail=["신청을 찾을 수 없습니다."])
    if item.assigned_org == auth.org_id:
        audit.log(db, request, "request.view", user=auth.user, target_type="request", target_id=item.id)
        db.commit()
        return {**_full(item, db), "mine": True}
    if item.status == "open":
        return {**_public(item), "mine": False}
    raise HTTPException(status_code=404, detail=["신청을 찾을 수 없습니다."])


@router.post("/requests/{request_id}/claim")
def claim(request_id: str, request: Request, auth: Auth = Depends(active_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    now = utcnow()
    result = db.execute(
        update(CareRequest)
        .where(CareRequest.id == request_id, CareRequest.status == "open")
        .values(status="assigned", assigned_to=auth.user.id, assigned_org=auth.org_id, assigned_at=now)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail=["이미 담당자가 정해졌거나 취소된 신청입니다."])
    audit.log(db, request, "request.claim", user=auth.user, target_type="request", target_id=request_id)
    db.commit()
    item = db.get(CareRequest, request_id)
    db.refresh(item)
    return {**_full(item, db), "mine": True}


@router.post("/requests/{request_id}/release")
def release(
    request_id: str, body: NoteBody, request: Request, auth: Auth = Depends(active_user), db: Session = Depends(get_db)
) -> dict[str, bool]:
    item = _mine(db, auth, request_id)
    if item.status != "assigned":
        raise HTTPException(status_code=409, detail=["담당 중인 신청만 해제할 수 있습니다."])
    item.status, item.assigned_to, item.assigned_org, item.assigned_at = "open", None, None, None
    audit.log(
        db, request, "request.release", user=auth.user, target_type="request", target_id=item.id,
        detail={"note": body.note.strip()[:100]},
    )
    db.commit()
    return {"ok": True}


@router.post("/requests/{request_id}/complete")
def complete(
    request_id: str, body: NoteBody, request: Request, auth: Auth = Depends(active_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    item = _mine(db, auth, request_id)
    if item.status != "assigned":
        raise HTTPException(status_code=409, detail=["담당 중인 신청만 완료할 수 있습니다."])
    note = body.note.strip()
    if len(note) > 300:
        raise HTTPException(status_code=422, detail=["처리 내용은 300자까지 쓸 수 있습니다."])
    item.status, item.closed_at, item.close_note = "done", utcnow(), note
    audit.log(db, request, "request.complete", user=auth.user, target_type="request", target_id=item.id)
    db.commit()
    return {**_full(item, db), "mine": True}


@router.post("/requests/{request_id}/link")
def link_patient(
    request_id: str, body: LinkBody, request: Request, auth: Auth = Depends(active_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    item = _mine(db, auth, request_id)
    patient = db.get(Patient, body.patient_id)
    if patient is None or patient.org_id != auth.org_id:
        raise HTTPException(status_code=404, detail=["환자를 찾을 수 없습니다."])
    item.patient_id = patient.id
    audit.log(
        db, request, "request.link", user=auth.user, target_type="request", target_id=item.id,
        detail={"patient": patient.id},
    )
    db.commit()
    return {**_full(item, db), "mine": True}


class IntakeService(ServiceModule):
    id = "intake"
    title = "신청 현황"
    description = "지역별 통합약물관리 신청 건수, 담당 지정"
    path = "/requests"
    router = router
