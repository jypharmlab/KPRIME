"""공지사항, 공개 홈의 요약, 운영 통계"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db, iso, utcnow
from ..services.cases.service import CaseReport, public_briefs
from ..services.intake.models import CareRequest
from ..services.intake.service import region_counts
from . import audit
from .deps import Auth, require_role, visitor
from .models import Notice, Organization, Patient, Record, User

router = APIRouter(tags=["공지·현황"])
admin_only = require_role("admin")
managers = require_role("admin", "manager")


class NoticeBody(BaseModel):
    title: Any = None
    body: Any = None
    is_public: Any = True
    pinned: Any = False


def _payload(item: Notice, *, full: bool = False) -> dict[str, Any]:
    data = {
        "id": item.id, "title": item.title, "is_public": item.is_public, "pinned": item.pinned,
        "created_at": iso(item.created_at), "updated_at": iso(item.updated_at),
    }
    if full:
        data["body"] = item.body
    return data


def _visible(auth: Auth | None):
    condition = Notice.deleted_at.is_(None)
    return condition if auth is not None else condition & Notice.is_public.is_(True)


def recent_notices(db: Session, auth: Auth | None, limit: int) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(Notice).where(_visible(auth)).order_by(Notice.pinned.desc(), Notice.created_at.desc()).limit(limit)
    ).all()
    return [_payload(r) for r in rows]


@router.get("/api/notices")
def list_notices(auth: Auth | None = Depends(visitor), db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"notices": recent_notices(db, auth, 100)}


@router.get("/api/notices/{notice_id}")
def get_notice(notice_id: str, auth: Auth | None = Depends(visitor), db: Session = Depends(get_db)) -> dict[str, Any]:
    item = db.scalar(select(Notice).where(Notice.id == notice_id, _visible(auth)))
    if item is None:
        raise HTTPException(status_code=404, detail=["공지를 찾을 수 없습니다."])
    return _payload(item, full=True)


def _clean(body: NoticeBody) -> dict[str, Any]:
    title = body.title.strip() if isinstance(body.title, str) else ""
    text = body.body.strip() if isinstance(body.body, str) else ""
    errors = []
    if not 2 <= len(title) <= 120:
        errors.append("제목은 2–120자로 입력하세요.")
    if not 2 <= len(text) <= 5000:
        errors.append("내용은 2–5,000자로 입력하세요.")
    if not isinstance(body.is_public, bool) or not isinstance(body.pinned, bool):
        errors.append("공개·고정 값이 올바르지 않습니다.")
    if errors:
        raise HTTPException(status_code=422, detail=errors)
    return {"title": title, "body": text, "is_public": body.is_public, "pinned": body.pinned}


@router.post("/api/notices", status_code=201)
def create_notice(body: NoticeBody, request: Request, auth: Auth = Depends(admin_only), db: Session = Depends(get_db)) -> dict[str, Any]:
    item = Notice(author_id=auth.user.id, **_clean(body))
    db.add(item)
    db.flush()
    audit.log(db, request, "notice.create", user=auth.user, target_type="notice", target_id=item.id)
    db.commit()
    return _payload(item, full=True)


def _own(db: Session, notice_id: str) -> Notice:
    item = db.get(Notice, notice_id)
    if item is None or item.deleted_at is not None:
        raise HTTPException(status_code=404, detail=["공지를 찾을 수 없습니다."])
    return item


@router.patch("/api/notices/{notice_id}")
def update_notice(
    notice_id: str, body: NoticeBody, request: Request, auth: Auth = Depends(admin_only), db: Session = Depends(get_db)
) -> dict[str, Any]:
    item = _own(db, notice_id)
    for key, value in _clean(body).items():
        setattr(item, key, value)
    audit.log(db, request, "notice.update", user=auth.user, target_type="notice", target_id=item.id)
    db.commit()
    return _payload(item, full=True)


@router.delete("/api/notices/{notice_id}")
def delete_notice(notice_id: str, request: Request, auth: Auth = Depends(admin_only), db: Session = Depends(get_db)) -> dict[str, bool]:
    item = _own(db, notice_id)
    item.deleted_at = utcnow()
    audit.log(db, request, "notice.delete", user=auth.user, target_type="notice", target_id=item.id)
    db.commit()
    return {"ok": True}


# 공개 홈
@router.get("/api/public/home")
def public_home(auth: Auth | None = Depends(visitor), db: Session = Depends(get_db)) -> dict[str, Any]:
    regions = region_counts(db)
    return {
        "stats": {
            "open": sum(r["open"] for r in regions),
            "assigned": sum(r["assigned"] for r in regions),
            "done": sum(r["done"] for r in regions),
            "orgs": db.scalar(select(func.count()).select_from(Organization).where(Organization.is_active.is_(True))) or 0,
            "pharmacists": db.scalar(select(func.count()).select_from(User).where(User.is_active.is_(True))) or 0,
        },
        "regions": regions,
        "notices": recent_notices(db, auth, 4),
        "cases": public_briefs(db, 6),
    }


# 통계
@router.get("/api/admin/stats")
def stats(auth: Auth = Depends(managers), db: Session = Depends(get_db)) -> dict[str, Any]:
    now = utcnow()
    months = []
    year, month = now.year, now.month
    for _ in range(6):
        months.append(f"{year}-{month:02d}")
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    months.reverse()
    monthly = {m: {"month": m, "applied": 0, "done": 0} for m in months}
    rows = db.execute(select(CareRequest.created_at, CareRequest.closed_at, CareRequest.status, CareRequest.assigned_org)).all()
    by_org: dict[str, dict[str, int]] = {}
    for created, closed, status, org_id in rows:
        key = created.strftime("%Y-%m")
        if key in monthly:
            monthly[key]["applied"] += 1
        if status == "done" and closed and closed.strftime("%Y-%m") in monthly:
            monthly[closed.strftime("%Y-%m")]["done"] += 1
        if org_id and status in ("assigned", "done"):
            by_org.setdefault(org_id, {"assigned": 0, "done": 0})[status] += 1

    orgs = db.scalars(select(Organization).order_by(Organization.created_at)).all()
    if auth.user.role != "admin":
        orgs = [o for o in orgs if o.id == auth.org_id]

    def count(column):
        return dict(db.execute(select(column, func.count()).group_by(column)).all())

    users, patients, records = count(User.org_id), count(Patient.org_id), count(Record.org_id)
    cases = count(CaseReport.org_id)
    return {
        "monthly": list(monthly.values()),
        "orgs": [
            {
                "id": o.id, "name": o.name, "users": users.get(o.id, 0), "patients": patients.get(o.id, 0),
                "records": records.get(o.id, 0), "cases": cases.get(o.id, 0),
                "assigned": by_org.get(o.id, {}).get("assigned", 0), "done": by_org.get(o.id, {}).get("done", 0),
            }
            for o in orgs
        ],
    }
