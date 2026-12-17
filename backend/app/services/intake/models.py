"""통합약물관리 신청 테이블"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ...db import Base, utcnow
from ...platform.models import new_id

APPLICANTS = (("self", "본인"), ("family", "가족·보호자"))
AGE_BANDS = (("u60", "60세 미만"), ("60s", "60대"), ("70s", "70대"), ("80p", "80세 이상"))
MED_BANDS = (("1-4", "4개 이하"), ("5-9", "5–9개"), ("10p", "10개 이상"), ("unknown", "모름"))
REASONS = (
    ("many", "먹는 약이 너무 많다"),
    ("overlap", "겹치는 약이 있는지 알고 싶다"),
    ("side", "약 때문에 생긴 증상 같다"),
    ("how", "먹는 방법이 헷갈린다"),
    ("missed", "약을 자주 빠뜨린다"),
    ("other", "그 밖의 이유"),
)
STATUSES = (("open", "대기"), ("assigned", "담당 중"), ("done", "완료"), ("cancelled", "취소"))


class CareRequest(Base):
    __tablename__ = "care_requests"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    receipt: Mapped[str] = mapped_column(String(12), unique=True)
    sido: Mapped[str] = mapped_column(String(20), index=True)
    sigungu: Mapped[str] = mapped_column(String(20))
    name_enc: Mapped[str] = mapped_column(Text)
    phone_enc: Mapped[str] = mapped_column(Text)
    phone_hash: Mapped[str] = mapped_column(String(64), index=True)
    applicant: Mapped[str] = mapped_column(String(10))
    sex: Mapped[str] = mapped_column(String(1))
    age_band: Mapped[str] = mapped_column(String(10))
    med_band: Mapped[str] = mapped_column(String(10))
    reasons: Mapped[list[Any]] = mapped_column(JSON)
    note: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[str] = mapped_column(String(12), default="open", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    assigned_to: Mapped[str | None] = mapped_column(ForeignKey("users.id"), default=None, index=True)
    assigned_org: Mapped[str | None] = mapped_column(ForeignKey("organizations.id"), default=None, index=True)
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    close_note: Mapped[str] = mapped_column(String(300), default="")
    patient_id: Mapped[str | None] = mapped_column(ForeignKey("patients.id"), default=None)
