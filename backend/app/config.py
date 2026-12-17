"""실행 환경 설정"""
from __future__ import annotations

import json
import os
import secrets
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from cryptography.fernet import Fernet

BACKEND_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_DIR / "data"


@dataclass(frozen=True)
class Settings:
    env: str
    site_name: str
    site_notice: str
    database_url: str
    secret_key: str
    data_key: str
    cookie_secure: bool
    session_idle_minutes: int
    session_absolute_hours: int
    require_2fa: bool
    login_max_failures: int
    login_lock_minutes: int
    public_site: bool
    allow_signup: bool
    public_apply: bool

    @property
    def is_prod(self) -> bool:
        return self.env == "prod"


_DEFAULT_NOTICE = (
    "기관 승인 전에는 실제 환자 정보를 입력하지 마십시오."
)


def _flag(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    return default if raw is None or raw == "" else raw.strip().lower() in ("1", "true", "yes", "on")


def _dev_keys() -> dict[str, str]:
    path = DATA_DIR / "dev-keys.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    keys = {"SECRET_KEY": secrets.token_urlsafe(48), "DATA_KEY": Fernet.generate_key().decode()}
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(keys, indent=2), encoding="utf-8")
    return keys


@lru_cache
def get_settings() -> Settings:
    env = os.environ.get("APP_ENV", "dev").strip().lower()
    if env not in ("dev", "prod"):
        raise RuntimeError("APP_ENV 는 dev 또는 prod 여야 합니다.")
    prod = env == "prod"

    secret_key = os.environ.get("SECRET_KEY", "")
    data_key = os.environ.get("DATA_KEY", "")
    database_url = os.environ.get("DATABASE_URL", "")
    if prod:
        missing = [n for n, v in (("SECRET_KEY", secret_key), ("DATA_KEY", data_key), ("DATABASE_URL", database_url)) if not v]
        if missing:
            raise RuntimeError(f"운영 환경에는 {', '.join(missing)} 환경변수가 필요합니다 (.env.example 참고).")
        if len(secret_key) < 32:
            raise RuntimeError("SECRET_KEY 는 32자 이상이어야 합니다.")
    else:
        if not (secret_key and data_key):
            keys = _dev_keys()
            secret_key = secret_key or keys["SECRET_KEY"]
            data_key = data_key or keys["DATA_KEY"]
        if not database_url:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            database_url = f"sqlite:///{(DATA_DIR / 'dev.db').as_posix()}"
    try:
        Fernet(data_key.encode())
    except Exception as exc:
        raise RuntimeError("DATA_KEY 형식이 올바르지 않습니다. `python -m app.cli newkeys` 로 만드세요.") from exc

    return Settings(
        env=env,
        site_name=os.environ.get("SITE_NAME", "통합약물관리"),
        site_notice=os.environ.get("SITE_NOTICE", _DEFAULT_NOTICE),
        database_url=database_url,
        secret_key=secret_key,
        data_key=data_key,
        cookie_secure=_flag("COOKIE_SECURE", prod),
        session_idle_minutes=int(os.environ.get("SESSION_IDLE_MINUTES", "30")),
        session_absolute_hours=int(os.environ.get("SESSION_ABSOLUTE_HOURS", "12")),
        require_2fa=_flag("REQUIRE_2FA", prod),
        login_max_failures=int(os.environ.get("LOGIN_MAX_FAILURES", "5")),
        login_lock_minutes=int(os.environ.get("LOGIN_LOCK_MINUTES", "15")),
        public_site=_flag("PUBLIC_SITE", True),
        allow_signup=_flag("ALLOW_SIGNUP", not prod),
        public_apply=_flag("PUBLIC_APPLY", not prod),
    )
