"""비밀번호, 로그인 토큰, 저장 암호화, OTP"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import string
import time

import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError
from cryptography.fernet import Fernet, InvalidToken

from .config import get_settings

_hasher = PasswordHasher()
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (Argon2Error, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def password_problems(password: str, username: str = "") -> list[str]:
    problems: list[str] = []
    kinds = sum(bool(re.search(p, password)) for p in (r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z0-9]"))
    if len(password) > 128:
        problems.append("비밀번호는 128자 이하여야 합니다.")
    elif not ((kinds >= 3 and len(password) >= 8) or (kinds >= 2 and len(password) >= 10)):
        problems.append("비밀번호는 영문 대·소문자, 숫자, 특수문자 중 2종류 이상을 섞어 10자 이상(3종류 이상이면 8자 이상)이어야 합니다.")
    if username and len(username) >= 3 and username.lower() in password.lower():
        problems.append("비밀번호에 아이디를 넣을 수 없습니다.")
    if re.search(r"(.)\1{3,}", password):
        problems.append("같은 글자를 4번 이상 이어 쓸 수 없습니다.")
    return problems


def temporary_password() -> str:
    alphabet = string.ascii_letters.replace("l", "").replace("I", "").replace("O", "") + "23456789"
    while True:
        value = "".join(secrets.choice(alphabet) for _ in range(14))
        if not password_problems(value):
            return value


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _fernet() -> Fernet:
    return Fernet(get_settings().data_key.encode())


def encrypt(text: str) -> str:
    return _fernet().encrypt(text.encode()).decode()


def decrypt(token: str) -> str:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken:
        return "(읽을 수 없음)"


def lookup_hash(scope: str, value: str) -> str:
    message = f"{scope}:{value.strip().upper()}".encode()
    return hmac.new(get_settings().secret_key.encode(), message, hashlib.sha256).hexdigest()


# OTP (2단계 인증)
def new_totp_secret() -> str:
    return pyotp.random_base32()


def totp_uri(secret: str, username: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=username, issuer_name=get_settings().site_name)


def verify_totp(secret: str, code: str, last_step: int | None) -> int | None:
    code = re.sub(r"\s", "", code or "")
    if not re.fullmatch(r"\d{6}", code):
        return None
    totp = pyotp.TOTP(secret)
    current = int(time.time()) // totp.interval
    for step in (current - 1, current, current + 1):
        if last_step is not None and step <= last_step:
            continue
        if hmac.compare_digest(totp.at(step * totp.interval), code):
            return step
    return None
