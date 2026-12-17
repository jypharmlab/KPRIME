"""관리 기능: 기관, 계정, 접속기록"""
from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..security import decrypt, hash_password, temporary_password
from . import audit
from .deps import Auth, require_role
from .models import ROLE_LABELS, ROLES, AuditLog, AuthSession, Organization, User
from .patients import iso

router = APIRouter(prefix="/api/admin", tags=["관리"])

_USERNAME = re.compile(r"[a-z0-9][a-z0-9._-]{2,49}")
admin_only = require_role("admin")
managers = require_role("admin", "manager")


class OrgBody(BaseModel):
    name: Any = None
    is_active: Any = None


class UserBody(BaseModel):
    username: Any = None
    display_name: Any = None
    role: Any = None
    org_id: Any = None
    is_active: Any = None


def org_payload(org: Organization, user_count: int = 0) -> dict[str, Any]:
    return {"id": org.id, "name": org.name, "is_active": org.is_active, "created_at": iso(org.created_at), "users": user_count}


def user_row(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "role": user.role,
        "role_label": ROLE_LABELS.get(user.role, user.role),
        "org": {"id": user.org_id, "name": user.org.name},
        "is_active": user.is_active,
        "must_change_password": user.must_change_password,
        "totp_enabled": user.totp_enabled,
        "locked": bool(user.locked_until),
        "last_login_at": iso(user.last_login_at),
        "created_at": iso(user.created_at),
        "license": decrypt(user.license_enc) if user.license_enc else "",
    }


# 기관
@router.get("/orgs")
def list_orgs(auth: Auth = Depends(managers), db: Session = Depends(get_db)) -> dict[str, Any]:
    query = select(Organization).order_by(Organization.created_at)
    if auth.user.role != "admin":
        query = query.where(Organization.id == auth.org_id)
    orgs = db.scalars(query).all()
    counts: dict[str, int] = {}
    for (org_id,) in db.execute(select(User.org_id)).all():
        counts[org_id] = counts.get(org_id, 0) + 1
    return {"orgs": [org_payload(o, counts.get(o.id, 0)) for o in orgs]}


def _org_name(value: Any) -> str:
    name = value.strip() if isinstance(value, str) else ""
    if not 2 <= len(name) <= 100:
        raise HTTPException(status_code=422, detail=["기관 이름은 2–100자로 입력하세요."])
    return name


@router.post("/orgs", status_code=201)
def create_org(body: OrgBody, request: Request, auth: Auth = Depends(admin_only), db: Session = Depends(get_db)) -> dict[str, Any]:
    name = _org_name(body.name)
    if db.scalar(select(Organization).where(Organization.name == name)):
        raise HTTPException(status_code=409, detail=["같은 이름의 기관이 이미 있습니다."])
    org = Organization(name=name)
    db.add(org)
    db.flush()
    audit.log(db, request, "org.create", user=auth.user, target_type="org", target_id=org.id, detail={"name": name})
    db.commit()
    return org_payload(org)


@router.patch("/orgs/{org_id}")
def update_org(
    org_id: str, body: OrgBody, request: Request, auth: Auth = Depends(admin_only), db: Session = Depends(get_db)
) -> dict[str, Any]:
    org = db.get(Organization, org_id)
    if org is None:
        raise HTTPException(status_code=404, detail=["기관을 찾을 수 없습니다."])
    changed: dict[str, Any] = {}
    if "name" in body.model_fields_set:
        name = _org_name(body.name)
        other = db.scalar(select(Organization).where(Organization.name == name, Organization.id != org.id))
        if other:
            raise HTTPException(status_code=409, detail=["같은 이름의 기관이 이미 있습니다."])
        if name != org.name:
            org.name = changed["name"] = name
    if "is_active" in body.model_fields_set:
        if not isinstance(body.is_active, bool):
            raise HTTPException(status_code=422, detail=["사용 여부 값이 올바르지 않습니다."])
        if org.id == auth.org_id and not body.is_active:
            raise HTTPException(status_code=422, detail=["자신이 속한 기관은 사용 중지할 수 없습니다."])
        if body.is_active != org.is_active:
            org.is_active = changed["is_active"] = body.is_active
    if changed:
        audit.log(db, request, "org.update", user=auth.user, target_type="org", target_id=org.id, detail=changed)
    db.commit()
    return org_payload(org)


# 계정
def _target_user(db: Session, auth: Auth, user_id: str) -> User:
    user = db.get(User, user_id)
    allowed = user is not None and (
        auth.user.role == "admin" or (user.org_id == auth.org_id and user.role == "member")
    )
    if not allowed:
        raise HTTPException(status_code=404, detail=["계정을 찾을 수 없습니다."])
    return user


@router.get("/users")
def list_users(auth: Auth = Depends(managers), db: Session = Depends(get_db)) -> dict[str, Any]:
    query = select(User).order_by(User.created_at)
    if auth.user.role != "admin":
        query = query.where(User.org_id == auth.org_id)
    return {
        "users": [user_row(u) for u in db.scalars(query).all()],
        "roles": [{"value": r, "label": ROLE_LABELS[r]} for r in ROLES],
    }


@router.post("/users", status_code=201)
def create_user(body: UserBody, request: Request, auth: Auth = Depends(managers), db: Session = Depends(get_db)) -> dict[str, Any]:
    errors: list[str] = []
    username = body.username.strip().lower() if isinstance(body.username, str) else ""
    if not _USERNAME.fullmatch(username):
        errors.append("아이디는 영문 소문자·숫자로 시작하는 3–50자(영문 소문자, 숫자, 점, 밑줄, 붙임표)로 입력하세요.")
    display_name = body.display_name.strip() if isinstance(body.display_name, str) else ""
    if not 1 <= len(display_name) <= 50:
        errors.append("이름은 1–50자로 입력하세요.")
    role = body.role if body.role in ROLES else None
    if role is None:
        errors.append("역할을 선택하세요.")
    if auth.user.role == "admin":
        org = db.get(Organization, body.org_id) if isinstance(body.org_id, str) else None
        if org is None:
            errors.append("기관을 선택하세요.")
    else:
        org = auth.user.org
        if role is not None and role != "member":
            errors.append("기관 관리자는 '사용자' 계정만 만들 수 있습니다.")
    if errors:
        raise HTTPException(status_code=422, detail=errors)
    if db.scalar(select(User).where(User.username == username)):
        raise HTTPException(status_code=409, detail=["이미 사용 중인 아이디입니다."])

    password = temporary_password()
    user = User(
        org_id=org.id, org=org, username=username, display_name=display_name, role=role,
        password_hash=hash_password(password), must_change_password=True,
    )
    db.add(user)
    db.flush()
    audit.log(
        db, request, "user.create", user=auth.user, org_id=org.id, target_type="user", target_id=user.id,
        detail={"username": username, "role": role},
    )
    db.commit()
    return {**user_row(user), "temporary_password": password}


@router.patch("/users/{user_id}")
def update_user(
    user_id: str, body: UserBody, request: Request, auth: Auth = Depends(managers), db: Session = Depends(get_db)
) -> dict[str, Any]:
    user = _target_user(db, auth, user_id)
    sent = body.model_fields_set
    changed: dict[str, Any] = {}
    if "display_name" in sent:
        name = body.display_name.strip() if isinstance(body.display_name, str) else ""
        if not 1 <= len(name) <= 50:
            raise HTTPException(status_code=422, detail=["이름은 1–50자로 입력하세요."])
        if name != user.display_name:
            user.display_name = changed["display_name"] = name
    if "role" in sent:
        if auth.user.role != "admin" or body.role not in ROLES:
            raise HTTPException(status_code=403, detail=["역할은 플랫폼 관리자만 바꿀 수 있습니다."])
        if user.id == auth.user.id and body.role != "admin":
            raise HTTPException(status_code=422, detail=["자신의 관리자 권한은 스스로 내릴 수 없습니다."])
        if body.role != user.role:
            changed["role"] = {"from": user.role, "to": body.role}
            user.role = body.role
    if "is_active" in sent:
        if not isinstance(body.is_active, bool):
            raise HTTPException(status_code=422, detail=["사용 여부 값이 올바르지 않습니다."])
        if user.id == auth.user.id and not body.is_active:
            raise HTTPException(status_code=422, detail=["자신의 계정은 사용 중지할 수 없습니다."])
        if body.is_active != user.is_active:
            user.is_active = changed["is_active"] = body.is_active
            if body.is_active:
                user.failed_logins, user.locked_until = 0, None
            else:
                db.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
    if changed:
        audit.log(
            db, request, "user.update", user=auth.user, org_id=user.org_id, target_type="user", target_id=user.id,
            detail=changed,
        )
    db.commit()
    return user_row(user)


@router.post("/users/{user_id}/reset-password")
def reset_password(user_id: str, request: Request, auth: Auth = Depends(managers), db: Session = Depends(get_db)) -> dict[str, Any]:
    user = _target_user(db, auth, user_id)
    if user.id == auth.user.id:
        raise HTTPException(status_code=422, detail=["자신의 비밀번호는 '내 계정'에서 바꾸세요."])
    password = temporary_password()
    user.password_hash = hash_password(password)
    user.must_change_password = True
    user.failed_logins, user.locked_until = 0, None
    db.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
    audit.log(db, request, "user.reset_password", user=auth.user, org_id=user.org_id, target_type="user", target_id=user.id)
    db.commit()
    return {**user_row(user), "temporary_password": password}


@router.post("/users/{user_id}/reset-totp")
def reset_totp(user_id: str, request: Request, auth: Auth = Depends(managers), db: Session = Depends(get_db)) -> dict[str, Any]:
    user = _target_user(db, auth, user_id)
    user.totp_secret, user.totp_enabled, user.totp_last_step = None, False, None
    db.execute(delete(AuthSession).where(AuthSession.user_id == user.id, AuthSession.id != auth.session.id))
    audit.log(db, request, "user.reset_totp", user=auth.user, org_id=user.org_id, target_type="user", target_id=user.id)
    db.commit()
    return user_row(user)


# 접속기록
@router.get("/audit")
def list_audit(
    request: Request,
    before: int | None = None,
    action: str = "",
    username: str = "",
    limit: int = 100,
    auth: Auth = Depends(managers),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    limit = max(1, min(limit, 200))
    query = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit + 1)
    if auth.user.role != "admin":
        query = query.where(AuditLog.org_id == auth.org_id)
    if before:
        query = query.where(AuditLog.id < before)
    if action:
        query = query.where(AuditLog.action.like(f"{action}%"))
    if username:
        query = query.where(AuditLog.username == username.strip().lower())
    rows = db.scalars(query).all()
    more = len(rows) > limit
    rows = rows[:limit]
    orgs = {o.id: o.name for o in db.scalars(select(Organization)).all()}
    if before is None:
        audit.log(db, request, "audit.view", user=auth.user)
        db.commit()
    return {
        "logs": [
            {
                "id": row.id,
                "at": iso(row.at),
                "username": row.username,
                "org": orgs.get(row.org_id or "", ""),
                "action": row.action,
                "action_label": audit.ACTION_LABELS.get(row.action, row.action),
                "target_type": row.target_type,
                "target_id": row.target_id,
                "ip": row.ip,
                "detail": row.detail,
            }
            for row in rows
        ],
        "next_before": rows[-1].id if more and rows else None,
        "actions": [{"value": k, "label": v} for k, v in audit.ACTION_LABELS.items()],
    }
