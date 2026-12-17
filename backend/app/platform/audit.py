"""접속기록 남기기"""
from __future__ import annotations

from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from .models import AuditLog, User

# 화면에 보여줄 이름
ACTION_LABELS = {
    "login.success": "로그인",
    "login.failure": "로그인 실패",
    "login.locked": "계정 잠김",
    "logout": "로그아웃",
    "password.change": "비밀번호 변경",
    "totp.enable": "OTP 등록",
    "patient.create": "환자 등록",
    "patient.view": "환자 조회",
    "patient.update": "환자 정보 수정",
    "patient.list": "환자 목록 조회",
    "record.create": "기록 저장",
    "record.view": "기록 조회",
    "record.delete": "기록 삭제",
    "user.create": "계정 생성",
    "user.update": "계정 변경",
    "user.reset_password": "비밀번호 초기화",
    "user.reset_totp": "OTP 초기화",
    "org.create": "기관 등록",
    "org.update": "기관 변경",
    "audit.view": "접속기록 조회",
    "signup.request": "가입 신청",
    "signup.approve": "가입 승인",
    "signup.reject": "가입 반려",
    "request.apply": "관리 신청 접수",
    "request.list": "담당 신청 목록 조회",
    "request.view": "신청 조회",
    "request.claim": "신청 담당",
    "request.release": "담당 해제",
    "request.complete": "신청 완료",
    "request.link": "신청·환자 연결",
    "request.cancel": "신청 취소 (신청인)",
    "medication.add": "복용약 추가",
    "medication.update": "복용약 수정",
    "medication.delete": "복용약 삭제",
    "notice.create": "공지 등록",
    "notice.update": "공지 수정",
    "notice.delete": "공지 삭제",
    "case.create": "사례 등록",
    "case.update": "사례 수정",
    "case.delete": "사례 삭제",
}


def client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


def log(
    db: Session,
    request: Request,
    action: str,
    *,
    user: User | None = None,
    username: str = "",
    org_id: str | None = None,
    target_type: str = "",
    target_id: str = "",
    detail: dict[str, Any] | None = None,
) -> None:
    db.add(
        AuditLog(
            user_id=user.id if user else None,
            username=user.username if user else username[:50],
            org_id=org_id or (user.org_id if user else None),
            action=action,
            target_type=target_type,
            target_id=target_id,
            ip=client_ip(request),
            detail=detail or {},
        )
    )
