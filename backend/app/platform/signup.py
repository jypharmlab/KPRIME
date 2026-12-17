"""가입 신청과 승인"""
from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import ratelimit
from ..config import get_settings
from ..db import get_db, utcnow
from ..security import decrypt, encrypt, hash_password, lookup_hash, password_problems
from . import audit
from .deps import Auth, require_role
from .models import ROLES, Organization, SignupRequest, User
from .patients import iso

router = APIRouter(tags=["가입 신청"])
_USERNAME = re.compile(r"[a-z0-9][a-z0-9._-]{2,49}")
admin_only = require_role("admin")


class SignupBody(BaseModel):
    username: Any = None
    display_name: Any = None
    affiliation: Any = None
    license: Any = None
    password: Any = None


class DecisionBody(BaseModel):
    org_id: Any = None
    new_org_name: Any = None
    role: Any = "member"


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


@router.post("/api/auth/signup", status_code=201)
def signup(body: SignupBody, request: Request, db: Session = Depends(get_db)) -> dict[str, bool]:
    if not get_settings().allow_signup:
        raise HTTPException(status_code=403, detail=["지금은 가입 신청을 받지 않습니다."])
    ratelimit.limit(request, "signup", times=5, seconds=600)

    username = _text(body.username).lower()
    name, affiliation = _text(body.display_name), _text(body.affiliation)
    password = body.password if isinstance(body.password, str) else ""
    errors: list[str] = []
    if not _USERNAME.fullmatch(username):
        errors.append("아이디는 영문 소문자·숫자로 시작하는 3–50자입니다.")
    if not 1 <= len(name) <= 50:
        errors.append("이름을 입력하세요.")
    if not 2 <= len(affiliation) <= 100:
        errors.append("소속을 입력하세요.")
    license_no = re.sub(r"\D", "", body.license) if isinstance(body.license, str) else ""
    if not 1 <= len(license_no) <= 6 or int(license_no) == 0:
        errors.append("약사 면허번호를 숫자로 입력하세요.")
    errors += password_problems(password, username)
    if errors:
        raise HTTPException(status_code=422, detail=errors)

    taken = db.scalar(select(User).where(User.username == username)) or db.scalar(
        select(SignupRequest).where(SignupRequest.username == username, SignupRequest.status == "pending")
    )
    if taken:
        raise HTTPException(status_code=409, detail=["이미 사용 중인 아이디입니다."])

    db.add(SignupRequest(
        username=username, display_name=name, affiliation=affiliation, password_hash=hash_password(password),
        license_enc=encrypt(license_no), license_hash=lookup_hash("license", license_no),
    ))
    audit.log(db, request, "signup.request", username=username, detail={"affiliation": affiliation})
    db.commit()
    return {"ok": True}


def _row(item: SignupRequest, db: Session) -> dict[str, Any]:
    same = 0
    if item.license_hash:
        same += len(db.scalars(select(User.id).where(User.license_hash == item.license_hash)).all())
        same += len(db.scalars(select(SignupRequest.id).where(
            SignupRequest.license_hash == item.license_hash, SignupRequest.status == "pending", SignupRequest.id != item.id,
        )).all())
    return {
        "id": item.id,
        "username": item.username,
        "display_name": item.display_name,
        "affiliation": item.affiliation,
        "license": decrypt(item.license_enc) if item.license_enc else "",
        "license_duplicate": same > 0,
        "status": item.status,
        "created_at": iso(item.created_at),
    }


@router.get("/api/admin/signups")
def list_signups(_: Auth = Depends(admin_only), db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.scalars(
        select(SignupRequest).where(SignupRequest.status == "pending").order_by(SignupRequest.created_at)
    ).all()
    return {"signups": [_row(r, db) for r in rows]}


def _pending(db: Session, signup_id: str) -> SignupRequest:
    item = db.get(SignupRequest, signup_id)
    if item is None or item.status != "pending":
        raise HTTPException(status_code=404, detail=["처리할 가입 신청이 없습니다."])
    return item


@router.post("/api/admin/signups/{signup_id}/approve")
def approve(
    signup_id: str, body: DecisionBody, request: Request, auth: Auth = Depends(admin_only), db: Session = Depends(get_db)
) -> dict[str, Any]:
    item = _pending(db, signup_id)
    if body.role not in ROLES:
        raise HTTPException(status_code=422, detail=["역할을 선택하세요."])
    new_name = _text(body.new_org_name)
    if new_name:
        if not 2 <= len(new_name) <= 100:
            raise HTTPException(status_code=422, detail=["기관 이름은 2–100자입니다."])
        org = db.scalar(select(Organization).where(Organization.name == new_name))
        if org is None:
            org = Organization(name=new_name)
            db.add(org)
            db.flush()
            audit.log(db, request, "org.create", user=auth.user, target_type="org", target_id=org.id, detail={"name": new_name})
    else:
        org = db.get(Organization, body.org_id) if isinstance(body.org_id, str) else None
        if org is None or not org.is_active:
            raise HTTPException(status_code=422, detail=["소속 기관을 선택하세요."])
    if db.scalar(select(User).where(User.username == item.username)):
        raise HTTPException(status_code=409, detail=["같은 아이디의 계정이 이미 있습니다. 신청을 반려하세요."])

    user = User(
        org_id=org.id, username=item.username, display_name=item.display_name, role=body.role,
        password_hash=item.password_hash, must_change_password=False, password_changed_at=utcnow(),
        license_enc=item.license_enc, license_hash=item.license_hash,
    )
    db.add(user)
    db.flush()
    item.status, item.decided_by, item.decided_at = "approved", auth.user.id, utcnow()
    audit.log(
        db, request, "signup.approve", user=auth.user, org_id=org.id, target_type="user", target_id=user.id,
        detail={"username": user.username, "role": user.role},
    )
    db.commit()
    return {"ok": True, "user_id": user.id}


@router.post("/api/admin/signups/{signup_id}/reject")
def reject(signup_id: str, request: Request, auth: Auth = Depends(admin_only), db: Session = Depends(get_db)) -> dict[str, bool]:
    item = _pending(db, signup_id)
    item.status, item.decided_by, item.decided_at = "rejected", auth.user.id, utcnow()
    item.password_hash = "-"
    item.license_enc, item.license_hash = None, None
    audit.log(db, request, "signup.reject", user=auth.user, detail={"username": item.username})
    db.commit()
    return {"ok": True}
