"""요청자 확인과 권한 검사"""
from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import timedelta

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db, utcnow
from ..security import hash_token
from .models import AuthSession, User

SESSION_COOKIE = "sid"


@dataclass
class Auth:
    session: AuthSession
    user: User

    @property
    def org_id(self) -> str:
        return self.user.org_id

    def todo(self) -> list[str]:
        steps = []
        if self.user.must_change_password:
            steps.append("change_password")
        if get_settings().require_2fa and not self.user.totp_enabled:
            steps.append("enroll_totp")
        return steps


def load_session(request: Request, db: Session) -> AuthSession | None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    session = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_token(token)))
    if session is None:
        return None
    settings = get_settings()
    now = utcnow()
    idle_limit = session.last_seen_at + timedelta(minutes=settings.session_idle_minutes)
    user = session.user
    if now >= session.expires_at or now >= idle_limit or not user.is_active or not user.org.is_active:
        db.delete(session)
        db.commit()
        return None
    if now - session.last_seen_at > timedelta(seconds=60):
        session.last_seen_at = now
        db.commit()
    return session


def _check_csrf(request: Request, session: AuthSession) -> None:
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    sent = request.headers.get("x-csrf-token", "")
    if not hmac.compare_digest(sent, session.csrf_token):
        raise HTTPException(status_code=403, detail=["요청을 확인할 수 없습니다. 화면을 새로고침한 뒤 다시 시도하세요."])


def signed_in(request: Request, db: Session = Depends(get_db)) -> Auth:
    session = load_session(request, db)
    if session is None or session.state != "active":
        raise HTTPException(status_code=401, detail=["로그인이 필요합니다."])
    _check_csrf(request, session)
    return Auth(session=session, user=session.user)


def maybe_user(request: Request, db: Session = Depends(get_db)) -> Auth | None:
    session = load_session(request, db)
    if session is None or session.state != "active":
        return None
    auth = Auth(session=session, user=session.user)
    return None if auth.todo() else auth


def visitor(auth: Auth | None = Depends(maybe_user)) -> Auth | None:
    if auth is None and not get_settings().public_site:
        raise HTTPException(status_code=401, detail=["로그인이 필요합니다."])
    return auth


def active_user(auth: Auth = Depends(signed_in)) -> Auth:
    if auth.todo():
        raise HTTPException(status_code=403, detail=["계정 설정을 먼저 마쳐야 합니다."])
    return auth


def require_role(*roles: str):
    def check(auth: Auth = Depends(active_user)) -> Auth:
        if auth.user.role not in roles:
            raise HTTPException(status_code=403, detail=["이 기능을 사용할 권한이 없습니다."])
        return auth

    return check
