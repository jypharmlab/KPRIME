"""테스트 공통 준비"""
import os
from pathlib import Path

from cryptography.fernet import Fernet

os.environ.update(
    APP_ENV="dev",
    SECRET_KEY="test-only-secret-key-0123456789abcdef-0123456789",
    DATA_KEY=Fernet.generate_key().decode(),
    DATABASE_URL="sqlite://",
    REQUIRE_2FA="0",
)
if not os.environ.get("PARAMS_FILE"):
    os.environ["PARAMS_FILE"] = str(Path(__file__).parent / "fake_parameters.json")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import db as appdb  # noqa: E402
from app.db import Base, SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.platform.models import Organization, User  # noqa: E402
from app.security import hash_password  # noqa: E402

PASSWORD = "Test-pass-2026"
_HASH = hash_password(PASSWORD)


@pytest.fixture(autouse=True)
def fresh_db(tmp_path):
    engine = appdb.configure(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def seed(fresh_db) -> dict[str, str]:
    with SessionLocal() as db:
        lab = Organization(name="연구실")
        hosp = Organization(name="가나병원")
        db.add_all([lab, hosp])
        db.flush()
        users = [
            User(org_id=lab.id, username="admin", display_name="관리자", role="admin"),
            User(org_id=lab.id, username="lab-user", display_name="연구실 사용자", role="member"),
            User(org_id=hosp.id, username="hosp-manager", display_name="병원 관리자", role="manager"),
            User(org_id=hosp.id, username="hosp-user", display_name="병원 약사", role="member"),
            User(org_id=hosp.id, username="hosp-user2", display_name="병원 약사 2", role="member"),
        ]
        for user in users:
            user.password_hash = _HASH
            user.must_change_password = False
        db.add_all(users)
        db.commit()
        return {"lab": lab.id, "hosp": hosp.id, **{u.username: u.id for u in users}}


class Api:
    """로그인 상태를 가진 시험용 클라이언트"""

    def __init__(self) -> None:
        self.client = TestClient(app)
        self.csrf = ""

    def login(self, username: str, password: str = PASSWORD):
        res = self.client.post("/api/auth/login", json={"username": username, "password": password})
        if res.status_code == 200 and res.json().get("csrf"):
            self.csrf = res.json()["csrf"]
        return res

    def _headers(self, extra=None):
        return {"X-CSRF-Token": self.csrf, **(extra or {})}

    def get(self, url, **kw):
        return self.client.get(url, **kw)

    def post(self, url, json=None, **kw):
        return self.client.post(url, json=json, headers=self._headers(kw.pop("headers", None)), **kw)

    def patch(self, url, json=None):
        return self.client.patch(url, json=json, headers=self._headers())

    def delete(self, url):
        return self.client.delete(url, headers=self._headers())


@pytest.fixture
def as_user(seed):
    def make(username: str) -> Api:
        api = Api()
        assert api.login(username).status_code == 200
        return api

    return make


@pytest.fixture
def api(as_user) -> Api:
    return as_user("lab-user")
