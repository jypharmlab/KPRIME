"""로그인·로그아웃, 비밀번호 변경, OTP(2단계 인증)"""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db, utcnow
from ..security import (
    decrypt,
    encrypt,
    hash_password,
    hash_token,
    needs_rehash,
    new_token,
    new_totp_secret,
    password_problems,
    totp_uri,
    verify_password,
    verify_totp,
)
from . import audit
from .deps import SESSION_COOKIE, Auth, _check_csrf, load_session, signed_in
from .models import ROLE_LABELS, AuthSession, User

router = APIRouter(prefix="/api/auth", tags=["로그인"])

_BAD_LOGIN = "아이디 또는 비밀번호가 올바르지 않습니다."
_PENDING_MINUTES = 5


class LoginBody(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class CodeBody(BaseModel):
    code: str = Field(min_length=1, max_length=12)


class PasswordBody(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=1, max_length=128)


def user_payload(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "role": user.role,
        "role_label": ROLE_LABELS.get(user.role, user.role),
        "org": {"id": user.org_id, "name": user.org.name},
        "totp_enabled": user.totp_enabled,
        "license": decrypt(user.license_enc) if user.license_enc else "",
    }


def me_payload(auth: Auth) -> dict[str, Any]:
    settings = get_settings()
    return {
        "user": user_payload(auth.user),
        "csrf": auth.session.csrf_token,
        "todo": auth.todo(),
        "idle_minutes": settings.session_idle_minutes,
    }


def _set_cookie(response: Response, token: str, max_age: int) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=get_settings().cookie_secure,
        path="/",
    )


def _start_session(db: Session, request: Request, response: Response, user: User, state: str) -> AuthSession:
    settings = get_settings()
    lifetime = (
        timedelta(minutes=_PENDING_MINUTES) if state == "pending_totp" else timedelta(hours=settings.session_absolute_hours)
    )
    token = new_token()
    session = AuthSession(
        token_hash=hash_token(token),
        user_id=user.id,
        user=user,
        state=state,
        csrf_token=new_token(),
        expires_at=utcnow() + lifetime,
        ip=audit.client_ip(request),
        user_agent=request.headers.get("user-agent", "")[:200],
    )
    db.add(session)
    _set_cookie(response, token, int(lifetime.total_seconds()))
    return session


def _count_failure(db: Session, request: Request, user: User, reason: str) -> None:
    settings = get_settings()
    user.failed_logins += 1
    audit.log(db, request, "login.failure", user=user, detail={"reason": reason})
    if user.failed_logins >= settings.login_max_failures:
        user.failed_logins = 0
        user.locked_until = utcnow() + timedelta(minutes=settings.login_lock_minutes)
        audit.log(db, request, "login.locked", user=user, detail={"minutes": settings.login_lock_minutes})


def _finish_login(db: Session, request: Request, response: Response, user: User) -> dict[str, Any]:
    user.failed_logins = 0
    user.locked_until = None
    user.last_login_at = utcnow()
    session = _start_session(db, request, response, user, "active")
    audit.log(db, request, "login.success", user=user)
    db.commit()
    return me_payload(Auth(session=session, user=user))


@router.get("/me")
def me(request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    settings = get_settings()
    public = {
        "site_name": settings.site_name,
        "site_notice": settings.site_notice,
        "require_2fa": settings.require_2fa,
        "public_site": settings.public_site,
        "allow_signup": settings.allow_signup,
        "public_apply": settings.public_apply,
    }
    session = load_session(request, db)
    if session is None:
        return {**public, "user": None, "step": None}
    if session.state != "active":
        return {**public, "user": None, "step": "totp"}
    return {**public, **me_payload(Auth(session=session, user=session.user)), "step": None}


@router.post("/login")
def login(body: LoginBody, request: Request, response: Response, db: Session = Depends(get_db)) -> dict[str, Any]:
    username = body.username.strip().lower()
    user = db.scalar(select(User).where(User.username == username))

    if user is None or not user.is_active or not user.org.is_active:
        verify_password(None, body.password)
        audit.log(db, request, "login.failure", username=username, detail={"reason": "unknown_or_inactive"})
        db.commit()
        raise HTTPException(status_code=401, detail=[_BAD_LOGIN])

    now = utcnow()
    if user.locked_until and user.locked_until > now:
        minutes = int((user.locked_until - now).total_seconds() // 60) + 1
        raise HTTPException(status_code=429, detail=[f"로그인 시도가 많아 계정이 잠겼습니다. {minutes}분 뒤에 다시 시도하세요."])

    if not verify_password(user.password_hash, body.password):
        _count_failure(db, request, user, "password")
        db.commit()
        raise HTTPException(status_code=401, detail=[_BAD_LOGIN])
    if get_settings().is_prod and password_problems(body.password, user.username):
        audit.log(db, request, "login.failure", user=user, detail={"reason": "weak_password"})
        db.commit()
        raise HTTPException(status_code=401, detail=["비밀번호가 보안 규칙에 맞지 않습니다. 관리자에게 초기화를 요청하세요."])

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)

    db.execute(delete(AuthSession).where(AuthSession.user_id == user.id, AuthSession.state == "pending_totp"))
    if user.totp_enabled:
        _start_session(db, request, response, user, "pending_totp")
        db.commit()
        return {"user": None, "step": "totp"}
    return {**_finish_login(db, request, response, user), "step": None}


@router.post("/totp")
def login_totp(body: CodeBody, request: Request, response: Response, db: Session = Depends(get_db)) -> dict[str, Any]:
    session = load_session(request, db)
    if session is None or session.state != "pending_totp":
        raise HTTPException(status_code=401, detail=["시간이 지나 처음부터 다시 로그인해야 합니다."])
    user = session.user
    now = utcnow()
    if user.locked_until and user.locked_until > now:
        db.delete(session)
        db.commit()
        raise HTTPException(status_code=429, detail=["로그인 시도가 많아 계정이 잠겼습니다. 잠시 뒤에 다시 시도하세요."])

    step = verify_totp(decrypt(user.totp_secret or ""), body.code, user.totp_last_step) if user.totp_secret else None
    if step is None:
        _count_failure(db, request, user, "totp")
        db.commit()
        raise HTTPException(status_code=401, detail=["코드가 올바르지 않습니다. 인증 앱에 지금 보이는 6자리를 입력하세요."])

    user.totp_last_step = step
    db.delete(session)
    return {**_finish_login(db, request, response, user), "step": None}


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> dict[str, bool]:
    session = load_session(request, db)
    if session is not None:
        if session.state == "active":
            _check_csrf(request, session)
            audit.log(db, request, "logout", user=session.user)
        db.delete(session)
        db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@router.post("/password")
def change_password(
    body: PasswordBody, request: Request, auth: Auth = Depends(signed_in), db: Session = Depends(get_db)
) -> dict[str, Any]:
    user = auth.user
    if not verify_password(user.password_hash, body.current_password):
        _count_failure(db, request, user, "password_change")
        db.commit()
        raise HTTPException(status_code=400, detail=["현재 비밀번호가 올바르지 않습니다."])
    problems = password_problems(body.new_password, user.username)
    if body.new_password == body.current_password:
        problems.append("새 비밀번호는 현재 비밀번호와 달라야 합니다.")
    if problems:
        raise HTTPException(status_code=422, detail=problems)

    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    user.password_changed_at = utcnow()
    user.failed_logins = 0
    db.execute(delete(AuthSession).where(AuthSession.user_id == user.id, AuthSession.id != auth.session.id))
    audit.log(db, request, "password.change", user=user)
    db.commit()
    return me_payload(auth)


@router.post("/totp/setup")
def totp_setup(request: Request, auth: Auth = Depends(signed_in), db: Session = Depends(get_db)) -> dict[str, str]:
    user = auth.user
    if user.totp_enabled:
        raise HTTPException(status_code=409, detail=["이미 OTP가 등록되어 있습니다. 다시 등록하려면 관리자에게 초기화를 요청하세요."])
    secret = new_totp_secret()
    user.totp_secret = encrypt(secret)
    db.commit()
    return {"secret": secret, "uri": totp_uri(secret, user.username)}


@router.post("/totp/enable")
def totp_enable(
    body: CodeBody, request: Request, auth: Auth = Depends(signed_in), db: Session = Depends(get_db)
) -> dict[str, Any]:
    user = auth.user
    if user.totp_enabled or not user.totp_secret:
        raise HTTPException(status_code=409, detail=["OTP 등록을 처음부터 다시 시작하세요."])
    step = verify_totp(decrypt(user.totp_secret), body.code, None)
    if step is None:
        raise HTTPException(status_code=400, detail=["코드가 올바르지 않습니다. 인증 앱에 지금 보이는 6자리를 입력하세요."])
    user.totp_enabled = True
    user.totp_last_step = step
    audit.log(db, request, "totp.enable", user=user)
    db.commit()
    return me_payload(auth)
