"""환자의 복용약 목록"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db, iso, utcnow
from . import audit
from .deps import Auth, active_user
from .models import Patient, PatientMedication

router = APIRouter(prefix="/api", tags=["복용약"])

_LIMITS = {"name": 100, "dose": 60, "frequency": 60, "purpose": 100, "prescriber": 60, "note": 200}
_NAMES = {"name": "약 이름", "dose": "용량", "frequency": "용법", "purpose": "복용 이유", "prescriber": "처방처", "note": "비고"}


class MedicationBody(BaseModel):
    name: Any = None
    dose: Any = None
    frequency: Any = None
    purpose: Any = None
    prescriber: Any = None
    note: Any = None
    is_active: Any = None


def medication_payload(item: PatientMedication) -> dict[str, Any]:
    return {
        "id": item.id, "name": item.name, "dose": item.dose, "frequency": item.frequency, "purpose": item.purpose,
        "prescriber": item.prescriber, "note": item.note, "is_active": item.is_active,
        "created_at": iso(item.created_at), "stopped_at": iso(item.stopped_at),
    }


def list_medications(db: Session, patient_id: str) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(PatientMedication)
        .where(PatientMedication.patient_id == patient_id)
        .order_by(PatientMedication.is_active.desc(), PatientMedication.created_at)
    ).all()
    return [medication_payload(r) for r in rows]


def _clean(body: MedicationBody, *, creating: bool) -> dict[str, Any]:
    values: dict[str, Any] = {}
    errors: list[str] = []
    for key, limit in _LIMITS.items():
        if key not in body.model_fields_set and not (creating and key == "name"):
            continue
        text = getattr(body, key)
        text = text.strip() if isinstance(text, str) else ""
        if key == "name" and not text:
            errors.append("약 이름을 입력하세요.")
        elif len(text) > limit:
            errors.append(f"{_NAMES[key]}은(는) {limit}자까지 쓸 수 있습니다.")
        values[key] = text
    if "is_active" in body.model_fields_set and not creating:
        if not isinstance(body.is_active, bool):
            errors.append("복용 여부 값이 올바르지 않습니다.")
        values["is_active"] = body.is_active
    if errors:
        raise HTTPException(status_code=422, detail=errors)
    return values


def _patient(db: Session, auth: Auth, patient_id: str) -> Patient:
    patient = db.get(Patient, patient_id)
    if patient is None or patient.org_id != auth.org_id:
        raise HTTPException(status_code=404, detail=["환자를 찾을 수 없습니다."])
    return patient


def _medication(db: Session, auth: Auth, medication_id: str) -> PatientMedication:
    item = db.get(PatientMedication, medication_id)
    if item is None or item.org_id != auth.org_id:
        raise HTTPException(status_code=404, detail=["약을 찾을 수 없습니다."])
    return item


@router.post("/patients/{patient_id}/medications", status_code=201)
def add_medication(
    patient_id: str, body: MedicationBody, request: Request, auth: Auth = Depends(active_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    patient = _patient(db, auth, patient_id)
    item = PatientMedication(org_id=auth.org_id, patient_id=patient.id, created_by=auth.user.id, **_clean(body, creating=True))
    db.add(item)
    patient.updated_at = utcnow()
    db.flush()
    audit.log(db, request, "medication.add", user=auth.user, target_type="patient", target_id=patient.id)
    db.commit()
    return medication_payload(item)


@router.patch("/medications/{medication_id}")
def update_medication(
    medication_id: str, body: MedicationBody, request: Request, auth: Auth = Depends(active_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    item = _medication(db, auth, medication_id)
    values = _clean(body, creating=False)
    if "is_active" in values and values["is_active"] != item.is_active:
        item.stopped_at = None if values["is_active"] else utcnow()
    for key, value in values.items():
        setattr(item, key, value)
    audit.log(
        db, request, "medication.update", user=auth.user, target_type="patient", target_id=item.patient_id,
        detail={"fields": sorted(values)},
    )
    db.commit()
    return medication_payload(item)


@router.delete("/medications/{medication_id}")
def delete_medication(
    medication_id: str, request: Request, auth: Auth = Depends(active_user), db: Session = Depends(get_db)
) -> dict[str, bool]:
    item = _medication(db, auth, medication_id)
    audit.log(db, request, "medication.delete", user=auth.user, target_type="patient", target_id=item.patient_id)
    db.delete(item)
    db.commit()
    return {"ok": True}
