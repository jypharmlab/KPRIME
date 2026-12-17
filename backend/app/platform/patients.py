"""환자와 기록"""
from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db, iso, utcnow
from ..security import decrypt, encrypt, lookup_hash
from ..services import SERVICES, get_service
from ..services.base import ServiceInputError
from . import audit
from .deps import Auth, active_user
from .medications import list_medications
from .models import Patient, Record, User

router = APIRouter(prefix="/api", tags=["환자와 기록"])

_RRN = re.compile(r"\d{6}\s*-?\s*[1-8]\d{6}")
LIST_LIMIT = 500


class PatientBody(BaseModel):
    code: Any = None
    sex: Any = None
    birth_year: Any = None
    ward: Any = None
    is_archived: Any = None


class RecordBody(BaseModel):
    service: str
    inputs: dict[str, Any]
    note: str = ""


def _clean_patient(body: PatientBody, *, creating: bool) -> tuple[dict[str, Any], list[str]]:
    values: dict[str, Any] = {}
    errors: list[str] = []
    sent = body.model_fields_set

    if "code" in sent or creating:
        code = body.code.strip() if isinstance(body.code, str) else ""
        if not 1 <= len(code) <= 40:
            errors.append("환자 번호는 1–40자로 입력하세요.")
        elif _RRN.search(code):
            errors.append("주민등록번호는 환자 번호로 쓸 수 없습니다. 기관에서 쓰는 환자 번호나 가명 코드를 입력하세요.")
        else:
            values["code"] = code
    if "sex" in sent or creating:
        if body.sex in ("M", "F"):
            values["sex"] = body.sex
        else:
            errors.append("성별을 선택하세요.")
    if "birth_year" in sent:
        year = body.birth_year
        if year in (None, ""):
            values["birth_year"] = None
        elif isinstance(year, bool) or not isinstance(year, int) or not 1900 <= year <= utcnow().year:
            errors.append(f"출생 연도는 1900–{utcnow().year} 사이로 입력하세요.")
        else:
            values["birth_year"] = year
    if "ward" in sent:
        ward = body.ward.strip() if isinstance(body.ward, str) else ""
        if len(ward) > 50:
            errors.append("병동·진료과는 50자 이하로 입력하세요.")
        else:
            values["ward"] = ward
    if "is_archived" in sent and not creating:
        if isinstance(body.is_archived, bool):
            values["is_archived"] = body.is_archived
        else:
            errors.append("보관 여부 값이 올바르지 않습니다.")
    return values, errors


def _get_patient(db: Session, auth: Auth, patient_id: str) -> Patient:
    patient = db.get(Patient, patient_id)
    if patient is None or patient.org_id != auth.org_id:
        raise HTTPException(status_code=404, detail=["환자를 찾을 수 없습니다."])
    return patient


def _names(db: Session, user_ids: set[str]) -> dict[str, str]:
    if not user_ids:
        return {}
    rows = db.execute(select(User.id, User.display_name).where(User.id.in_(user_ids))).all()
    return {uid: name for uid, name in rows}


def record_brief(record: Record, names: dict[str, str]) -> dict[str, Any]:
    service = get_service(record.service)
    return {
        "id": record.id,
        "patient_id": record.patient_id,
        "service": record.service,
        "service_title": service.title if service else record.service,
        "created_at": iso(record.created_at),
        "created_by": names.get(record.created_by, ""),
        "summary": record.summary,
        "note": record.note,
        "engine_version": record.engine_version,
    }


def patient_payload(patient: Patient, latest: dict[str, Any] | None = None, record_count: int = 0) -> dict[str, Any]:
    return {
        "id": patient.id,
        "code": decrypt(patient.code_enc),
        "sex": patient.sex,
        "birth_year": patient.birth_year,
        "age": utcnow().year - patient.birth_year if patient.birth_year else None,
        "ward": patient.ward,
        "is_archived": patient.is_archived,
        "created_at": iso(patient.created_at),
        "updated_at": iso(patient.updated_at),
        "record_count": record_count,
        "latest": latest,
    }


def _patient_rows(db: Session, org_id: str, *, archived: bool) -> list[dict[str, Any]]:
    patients = db.scalars(
        select(Patient)
        .where(Patient.org_id == org_id, Patient.is_archived == archived)
        .order_by(Patient.updated_at.desc())
        .limit(LIST_LIMIT)
    ).all()
    ids = [p.id for p in patients]
    records = (
        db.scalars(
            select(Record)
            .where(Record.patient_id.in_(ids), Record.deleted_at.is_(None))
            .order_by(Record.created_at.desc())
        ).all()
        if ids
        else []
    )
    names = _names(db, {r.created_by for r in records})
    latest: dict[str, dict[str, Any]] = {}
    risk: dict[str, dict[str, Any]] = {}
    counts: dict[str, int] = {}
    for r in records:
        counts[r.patient_id] = counts.get(r.patient_id, 0) + 1
        latest.setdefault(r.patient_id, record_brief(r, names))
        if r.service == "risk":
            risk.setdefault(r.patient_id, record_brief(r, names))
    rows = [{**patient_payload(p, latest.get(p.id), counts.get(p.id, 0)), "risk": risk.get(p.id)} for p in patients]
    rows.sort(key=lambda row: (row["latest"] or {}).get("created_at") or row["updated_at"], reverse=True)
    return rows


@router.get("/services")
def list_services(_: Auth = Depends(active_user)) -> dict[str, Any]:
    return {"services": [s.describe() for s in SERVICES if s.listed]}


@router.get("/dashboard")
def dashboard(request: Request, auth: Auth = Depends(active_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = _patient_rows(db, auth.org_id, archived=False)
    week_ago = utcnow() - timedelta(days=7)
    recent_records = db.scalar(
        select(func.count())
        .select_from(Record)
        .where(Record.org_id == auth.org_id, Record.deleted_at.is_(None), Record.created_at >= week_ago)
    )
    high = [row for row in rows if (row["risk"] or {}).get("summary", {}).get("top_level") == "high"]
    today = utcnow().date().isoformat()
    codes = {row["id"]: row["code"] for row in rows}
    upcoming = []
    for record in db.scalars(
        select(Record)
        .where(Record.org_id == auth.org_id, Record.service == "consult", Record.deleted_at.is_(None))
        .order_by(Record.created_at.desc())
        .limit(300)
    ):
        day = (record.inputs or {}).get("next_date") or ""
        if day >= today and record.patient_id in codes:
            upcoming.append({"date": day, "patient_id": record.patient_id, "code": codes[record.patient_id], "record_id": record.id})
    upcoming.sort(key=lambda item: item["date"])
    audit.log(db, request, "patient.list", user=auth.user, detail={"view": "dashboard", "count": min(len(rows), 8)})
    db.commit()
    return {
        "stats": {"patients": len(rows), "records_7d": recent_records or 0, "high_patients": len(high)},
        "recent": rows[:8],
        "upcoming": upcoming[:8],
        "services": [s.describe() for s in SERVICES if s.listed],
    }


@router.get("/patients")
def list_patients(
    request: Request, archived: bool = False, auth: Auth = Depends(active_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    rows = _patient_rows(db, auth.org_id, archived=archived)
    audit.log(db, request, "patient.list", user=auth.user, detail={"archived": archived, "count": len(rows)})
    db.commit()
    return {"patients": rows, "limit": LIST_LIMIT}


@router.post("/patients", status_code=201)
def create_patient(
    body: PatientBody, request: Request, auth: Auth = Depends(active_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    values, errors = _clean_patient(body, creating=True)
    if errors:
        raise HTTPException(status_code=422, detail=errors)
    patient = Patient(
        org_id=auth.org_id,
        code_enc=encrypt(values["code"]),
        code_hash=lookup_hash(auth.org_id, values["code"]),
        sex=values["sex"],
        birth_year=values.get("birth_year"),
        ward=values.get("ward", ""),
        created_by=auth.user.id,
    )
    db.add(patient)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=["이미 등록된 환자 번호입니다."]) from None
    audit.log(db, request, "patient.create", user=auth.user, target_type="patient", target_id=patient.id)
    db.commit()
    return patient_payload(patient)


@router.get("/patients/{patient_id}")
def get_patient(
    patient_id: str, request: Request, auth: Auth = Depends(active_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    patient = _get_patient(db, auth, patient_id)
    records = db.scalars(
        select(Record)
        .where(Record.patient_id == patient.id, Record.deleted_at.is_(None))
        .order_by(Record.created_at.desc())
    ).all()
    names = _names(db, {r.created_by for r in records})
    briefs = [record_brief(r, names) for r in records]
    audit.log(db, request, "patient.view", user=auth.user, target_type="patient", target_id=patient.id)
    db.commit()
    return {
        **patient_payload(patient, briefs[0] if briefs else None, len(briefs)),
        "records": briefs,
        "medications": list_medications(db, patient.id),
    }


@router.patch("/patients/{patient_id}")
def update_patient(
    patient_id: str,
    body: PatientBody,
    request: Request,
    auth: Auth = Depends(active_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    patient = _get_patient(db, auth, patient_id)
    values, errors = _clean_patient(body, creating=False)
    if errors:
        raise HTTPException(status_code=422, detail=errors)
    changed = []
    if "code" in values and values["code"] != decrypt(patient.code_enc):
        patient.code_enc = encrypt(values["code"])
        patient.code_hash = lookup_hash(auth.org_id, values["code"])
        changed.append("code")
    for key in ("sex", "birth_year", "ward", "is_archived"):
        if key in values and getattr(patient, key) != values[key]:
            setattr(patient, key, values[key])
            changed.append(key)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail=["이미 등록된 환자 번호입니다."]) from None
    if changed:
        audit.log(
            db, request, "patient.update", user=auth.user, target_type="patient", target_id=patient.id,
            detail={"fields": changed},
        )
    db.commit()
    return patient_payload(patient)


@router.post("/patients/{patient_id}/records", status_code=201)
def create_record(
    patient_id: str,
    body: RecordBody,
    request: Request,
    auth: Auth = Depends(active_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    patient = _get_patient(db, auth, patient_id)
    service = get_service(body.service)
    if service is None or service.status != "available" or not service.has_records:
        raise HTTPException(status_code=404, detail=["사용할 수 없는 서비스입니다."])
    note = body.note.strip()
    if len(note) > 500:
        raise HTTPException(status_code=422, detail=["메모는 500자 이하로 입력하세요."])
    try:
        content = service.build_record(body.inputs)
    except ServiceInputError as exc:
        raise HTTPException(status_code=422, detail=exc.messages) from None

    record = Record(
        org_id=auth.org_id,
        patient_id=patient.id,
        service=service.id,
        inputs=content.inputs,
        results=content.results,
        summary=content.summary,
        display=content.display,
        engine_version=content.engine_version,
        note=note,
        created_by=auth.user.id,
    )
    db.add(record)
    patient.updated_at = utcnow()
    db.flush()
    audit.log(
        db, request, "record.create", user=auth.user, target_type="record", target_id=record.id,
        detail={"patient": patient.id, "service": service.id},
    )
    db.commit()
    return record_brief(record, {auth.user.id: auth.user.display_name})


def _get_record(db: Session, auth: Auth, record_id: str) -> Record:
    record = db.get(Record, record_id)
    if record is None or record.org_id != auth.org_id or record.deleted_at is not None:
        raise HTTPException(status_code=404, detail=["기록을 찾을 수 없습니다."])
    return record


@router.get("/records/{record_id}")
def get_record(
    record_id: str, request: Request, auth: Auth = Depends(active_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    record = _get_record(db, auth, record_id)
    patient = db.get(Patient, record.patient_id)
    audit.log(
        db, request, "record.view", user=auth.user, target_type="record", target_id=record.id,
        detail={"patient": record.patient_id},
    )
    db.commit()
    return {
        **record_brief(record, _names(db, {record.created_by})),
        "inputs": record.inputs,
        "results": record.results,
        "display": record.display,
        "patient": patient_payload(patient) if patient else None,
        "can_delete": auth.user.role in ("admin", "manager") or record.created_by == auth.user.id,
    }


@router.delete("/records/{record_id}")
def delete_record(
    record_id: str, request: Request, auth: Auth = Depends(active_user), db: Session = Depends(get_db)
) -> dict[str, bool]:
    record = _get_record(db, auth, record_id)
    if auth.user.role not in ("admin", "manager") and record.created_by != auth.user.id:
        raise HTTPException(status_code=403, detail=["자신이 저장한 기록만 삭제할 수 있습니다."])
    record.deleted_at = utcnow()
    record.deleted_by = auth.user.id
    audit.log(
        db, request, "record.delete", user=auth.user, target_type="record", target_id=record.id,
        detail={"patient": record.patient_id},
    )
    db.commit()
    return {"ok": True}
