"""로그인, 환자, 기록, 관리"""
from datetime import timedelta

import pyotp
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select, text

from app.config import get_settings
from app.db import Base, SessionLocal, get_engine, utcnow
from app.main import app
from app.platform.models import AuditLog, AuthSession, Patient, Record, User
from app.security import decrypt, password_problems

from .conftest import PASSWORD, Api

RISK_INPUTS = {"age": 76, "sex": "M", "hx_aki": True}


def _patient(api: Api, code="P-0001", **extra) -> dict:
    res = api.post("/api/patients", json={"code": code, "sex": "M", "birth_year": 1950, **extra})
    assert res.status_code == 201, res.text
    return res.json()


def _record(api: Api, patient_id: str, inputs=None) -> dict:
    res = api.post(f"/api/patients/{patient_id}/records", json={"service": "risk", "inputs": inputs or RISK_INPUTS})
    assert res.status_code == 201, res.text
    return res.json()


def _actions(username: str | None = None) -> list[str]:
    with SessionLocal() as db:
        query = select(AuditLog).order_by(AuditLog.id)
        if username:
            query = query.where(AuditLog.username == username)
        return [row.action for row in db.scalars(query)]


# 로그인
def test_login_logout_and_session(seed):
    api = Api()
    assert api.get("/api/auth/me").json()["user"] is None
    assert api.get("/api/patients").status_code == 401

    res = api.login("lab-user")
    body = res.json()
    assert res.status_code == 200 and body["user"]["org"]["name"] == "연구실" and body["todo"] == []
    cookie = res.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert api.get("/api/auth/me").json()["user"]["username"] == "lab-user"
    assert api.get("/api/patients").status_code == 200

    assert api.post("/api/auth/logout").status_code == 200
    assert api.get("/api/patients").status_code == 401
    assert _actions("lab-user")[:1] == ["login.success"] and "logout" in _actions("lab-user")


def test_wrong_password_and_unknown_user_look_the_same(seed):
    a = Api().login("lab-user", "wrong-password")
    b = Api().login("no-such-user", "wrong-password")
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_account_locks_after_repeated_failures(seed):
    api = Api()
    for _ in range(get_settings().login_max_failures):
        assert api.login("lab-user", "wrong-password").status_code == 401
    locked = api.login("lab-user")
    assert locked.status_code == 429 and "잠겼습니다" in locked.json()["detail"][0]
    assert "login.locked" in _actions("lab-user")
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == "lab-user"))
        user.locked_until = utcnow() - timedelta(seconds=1)
        db.commit()
    assert api.login("lab-user").status_code == 200


def test_session_expires_when_idle(api):
    with SessionLocal() as db:
        session = db.scalar(select(AuthSession))
        session.last_seen_at = utcnow() - timedelta(minutes=get_settings().session_idle_minutes + 1)
        db.commit()
    assert api.get("/api/patients").status_code == 401
    with SessionLocal() as db:
        assert db.scalar(select(AuthSession)) is None


def test_changing_requests_need_the_csrf_value(api):
    res = api.client.post("/api/patients", json={"code": "P-1", "sex": "M"})
    assert res.status_code == 403
    assert api.post("/api/patients", json={"code": "P-1", "sex": "M"}).status_code == 201


def test_temporary_password_must_be_changed_first(as_user):
    admin = as_user("admin")
    made = admin.post("/api/admin/users", json={
        "username": "newbie", "display_name": "새 사용자", "role": "member", "org_id": admin.get("/api/auth/me").json()["user"]["org"]["id"],
    })
    assert made.status_code == 201
    temp = made.json()["temporary_password"]

    api = Api()
    assert api.login("newbie", temp).json()["todo"] == ["change_password"]
    assert api.get("/api/patients").status_code == 403
    weak = api.post("/api/auth/password", json={"current_password": temp, "new_password": "short1"})
    assert weak.status_code == 422
    same = api.post("/api/auth/password", json={"current_password": temp, "new_password": temp})
    assert same.status_code == 422
    ok = api.post("/api/auth/password", json={"current_password": temp, "new_password": "New-pass-2026!"})
    assert ok.status_code == 200 and ok.json()["todo"] == []
    assert api.get("/api/patients").status_code == 200
    assert Api().login("newbie", temp).status_code == 401


def test_password_rules():
    assert password_problems("Abcdef1234") == []
    assert password_problems("Abc123!x") == []
    assert password_problems("abcdefghij")
    assert password_problems("Ab1!")
    assert password_problems("Hong-2026-pass", username="hong")
    assert password_problems("Aaaaa12345")


def test_otp_enrolment_and_two_step_login(api):
    setup = api.post("/api/auth/totp/setup").json()
    assert setup["uri"].startswith("otpauth://totp/")
    totp = pyotp.TOTP(setup["secret"])
    assert api.post("/api/auth/totp/enable", json={"code": "000000"}).status_code == 400
    code = totp.now()
    assert api.post("/api/auth/totp/enable", json={"code": code}).status_code == 200
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == "lab-user"))
        assert setup["secret"] not in user.totp_secret and decrypt(user.totp_secret) == setup["secret"]

    second = Api()
    assert second.login("lab-user").json() == {"user": None, "step": "totp"}
    assert second.get("/api/patients").status_code == 401
    assert second.get("/api/auth/me").json()["step"] == "totp"
    assert second.client.post("/api/auth/totp", json={"code": "123456"}).status_code == 401
    assert second.client.post("/api/auth/totp", json={"code": code}).status_code == 401
    with SessionLocal() as db:
        step = db.scalar(select(User.totp_last_step).where(User.username == "lab-user"))
    done = second.client.post("/api/auth/totp", json={"code": totp.at((step + 1) * 30)})
    assert done.status_code == 200 and done.json()["user"]["totp_enabled"] is True
    second.csrf = done.json()["csrf"]
    assert second.get("/api/patients").status_code == 200


def test_otp_can_be_required_for_everyone(seed, monkeypatch):
    monkeypatch.setenv("REQUIRE_2FA", "1")
    get_settings.cache_clear()
    try:
        api = Api()
        assert api.login("lab-user").json()["todo"] == ["enroll_totp"]
        assert api.get("/api/patients").status_code == 403
        secret = api.post("/api/auth/totp/setup").json()["secret"]
        done = api.post("/api/auth/totp/enable", json={"code": pyotp.TOTP(secret).now()})
        assert done.json()["todo"] == [] and api.get("/api/patients").status_code == 200
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


# 환자
def test_patient_create_update_and_validation(api):
    patient = _patient(api, "P-0001", ward="내과")
    assert patient["code"] == "P-0001" and patient["age"] == utcnow().year - 1950
    assert api.post("/api/patients", json={"code": "p-0001", "sex": "F"}).status_code == 409
    rrn = api.post("/api/patients", json={"code": "500101-1234567", "sex": "M"})
    assert rrn.status_code == 422 and "주민등록번호" in rrn.json()["detail"][0]
    assert api.post("/api/patients", json={"code": "", "sex": "X", "birth_year": 1800}).status_code == 422

    res = api.patch(f"/api/patients/{patient['id']}", json={"ward": "외과", "is_archived": True})
    assert res.status_code == 200 and res.json()["ward"] == "외과"
    assert api.get("/api/patients").json()["patients"] == []
    assert [p["code"] for p in api.get("/api/patients?archived=true").json()["patients"]] == ["P-0001"]


def test_patient_number_is_encrypted_in_the_database(api):
    _patient(api, "P-SECRET-77")
    with get_engine().connect() as connection:
        row = connection.execute(text("SELECT code_enc, code_hash FROM patients")).one()
    assert "P-SECRET-77" not in row.code_enc and "P-SECRET-77" not in row.code_hash
    assert decrypt(row.code_enc) == "P-SECRET-77"


def test_organizations_cannot_see_each_other(as_user):
    lab, hosp = as_user("lab-user"), as_user("hosp-user")
    patient = _patient(lab, "P-0001")
    record = _record(lab, patient["id"])
    _patient(hosp, "P-0001")

    assert [p["id"] for p in hosp.get("/api/patients").json()["patients"]] != [patient["id"]]
    assert hosp.get(f"/api/patients/{patient['id']}").status_code == 404
    assert hosp.patch(f"/api/patients/{patient['id']}", json={"ward": "x"}).status_code == 404
    assert hosp.post(f"/api/patients/{patient['id']}/records", json={"service": "risk", "inputs": RISK_INPUTS}).status_code == 404
    assert hosp.get(f"/api/records/{record['id']}").status_code == 404
    assert hosp.delete(f"/api/records/{record['id']}").status_code == 404
    admin_of_lab = as_user("admin")
    hosp_patient = hosp.get("/api/patients").json()["patients"][0]
    assert admin_of_lab.get(f"/api/patients/{hosp_patient['id']}").status_code == 404


# 기록
def test_record_is_computed_on_the_server_and_kept_as_saved(api):
    patient = _patient(api)
    res = api.post(f"/api/patients/{patient['id']}/records", json={
        "service": "risk", "inputs": {**RISK_INPUTS, "score": 0, "results": "저위험"}, "note": " 입원 시 평가 ",
    })
    brief = res.json()
    assert res.status_code == 201 and brief["note"] == "입원 시 평가" and brief["created_by"] == "연구실 사용자"
    top = brief["summary"]["items"][0]
    assert (top["title"], top["value"], top["level"]) == ("급성 신손상", "12점", "high")
    assert brief["summary"]["high"] == 1 and brief["summary"]["top_level"] == "high"

    full = api.get(f"/api/records/{brief['id']}").json()
    assert full["inputs"] == RISK_INPUTS and full["engine_version"]
    assert {"label": "급성 신손상 병력", "value": "해당"}.items() <= full["display"][2].items()
    aki = next(r for r in full["results"]["results"] if r["id"] == "aki_older")
    assert aki["score"] == 12 and any(m["id"] == "aki_older" for m in full["results"]["models"])

    listed = api.get(f"/api/patients/{patient['id']}").json()
    assert listed["record_count"] == 1 and listed["latest"]["id"] == brief["id"]
    row = api.get("/api/patients").json()["patients"][0]
    assert row["latest"]["summary"]["top_level"] == "high" and row["risk"]["id"] == brief["id"]
    dash = api.get("/api/dashboard").json()
    assert dash["stats"] == {"patients": 1, "records_7d": 1, "high_patients": 1} and [s["id"] for s in dash["services"]] == ["intake", "risk", "cases"]


@pytest.mark.parametrize("inputs,message", [
    ({"sex": "M"}, "나이와 성별"),
    ({"age": 50, "sex": "M"}, "계산된 모델이 없어"),
    ({"age": 300, "sex": "M"}, "범위"),
])
def test_record_needs_valid_inputs(api, inputs, message):
    patient = _patient(api)
    res = api.post(f"/api/patients/{patient['id']}/records", json={"service": "risk", "inputs": inputs})
    assert res.status_code == 422 and message in res.json()["detail"][0]


def test_unknown_service_is_rejected(api):
    patient = _patient(api)
    res = api.post(f"/api/patients/{patient['id']}/records", json={"service": "nope", "inputs": {}})
    assert res.status_code == 404


def test_record_delete_rules(as_user):
    author, colleague, manager = as_user("hosp-user"), as_user("hosp-user2"), as_user("hosp-manager")
    patient = _patient(author)
    first, second = _record(author, patient["id"]), _record(author, patient["id"])

    assert colleague.get(f"/api/records/{first['id']}").json()["can_delete"] is False
    assert colleague.delete(f"/api/records/{first['id']}").status_code == 403
    assert author.delete(f"/api/records/{first['id']}").status_code == 200
    assert manager.delete(f"/api/records/{second['id']}").status_code == 200
    assert author.get(f"/api/records/{first['id']}").status_code == 404
    assert author.get(f"/api/patients/{patient['id']}").json()["records"] == []
    with SessionLocal() as db:
        kept = db.get(Record, first["id"])
        assert kept.inputs == RISK_INPUTS and kept.deleted_at is not None and kept.deleted_by


# 접속기록
def test_access_is_logged_without_patient_content(as_user):
    api = as_user("hosp-user")
    patient = _patient(api, "P-SECRET-77")
    record = _record(api, patient["id"])
    api.get(f"/api/patients/{patient['id']}")
    api.get(f"/api/records/{record['id']}")
    api.patch(f"/api/patients/{patient['id']}", json={"ward": "내과"})

    actions = _actions("hosp-user")
    for expected in ("login.success", "patient.create", "record.create", "patient.view", "record.view", "patient.update"):
        assert expected in actions, expected
    with SessionLocal() as db:
        rows = db.scalars(select(AuditLog)).all()
        assert all("P-SECRET-77" not in str(row.detail) for row in rows)
        update = next(row for row in rows if row.action == "patient.update")
        assert update.detail == {"fields": ["ward"]} and update.target_id == patient["id"]


def test_audit_log_visibility(as_user):
    as_user("lab-user")
    member, manager, admin = as_user("hosp-user"), as_user("hosp-manager"), as_user("admin")
    assert member.get("/api/admin/audit").status_code == 403
    mine = manager.get("/api/admin/audit").json()["logs"]
    assert mine and {row["org"] for row in mine} == {"가나병원"}
    everything = admin.get("/api/admin/audit").json()["logs"]
    assert {"연구실", "가나병원"} <= {row["org"] for row in everything}
    assert "audit.view" in _actions("admin")
    page = admin.get("/api/admin/audit?limit=2").json()
    assert len(page["logs"]) == 2 and page["next_before"] == page["logs"][-1]["id"]


# 계정·기관 관리
def test_admin_manages_orgs_and_users(as_user, seed):
    admin = as_user("admin")
    org = admin.post("/api/admin/orgs", json={"name": "다라병원"})
    assert org.status_code == 201
    assert admin.post("/api/admin/orgs", json={"name": "다라병원"}).status_code == 409
    made = admin.post("/api/admin/users", json={
        "username": "Dara.Manager", "display_name": "다라 관리자", "role": "manager", "org_id": org.json()["id"],
    })
    assert made.status_code == 201 and made.json()["username"] == "dara.manager"
    assert admin.post("/api/admin/users", json={
        "username": "dara.manager", "display_name": "중복", "role": "member", "org_id": org.json()["id"],
    }).status_code == 409
    bad = admin.post("/api/admin/users", json={"username": "x", "display_name": "", "role": "boss", "org_id": "none"})
    assert bad.status_code == 422 and len(bad.json()["detail"]) == 4

    user_id = made.json()["id"]
    assert admin.patch(f"/api/admin/users/{user_id}", json={"role": "member"}).json()["role"] == "member"
    assert admin.patch(f"/api/admin/users/{seed['admin']}", json={"role": "member"}).status_code == 422
    assert admin.patch(f"/api/admin/users/{seed['admin']}", json={"is_active": False}).status_code == 422
    assert admin.patch(f"/api/admin/orgs/{seed['lab']}", json={"is_active": False}).status_code == 422
    for expected in ("org.create", "user.create", "user.update"):
        assert expected in _actions("admin")


def test_manager_is_limited_to_own_members(as_user, seed):
    manager = as_user("hosp-manager")
    assert {u["org"]["name"] for u in manager.get("/api/admin/users").json()["users"]} == {"가나병원"}
    assert manager.post("/api/admin/users", json={"username": "hosp-new", "display_name": "새 약사", "role": "member"}).status_code == 201
    assert manager.post("/api/admin/users", json={"username": "hosp-boss", "display_name": "x", "role": "manager"}).status_code == 422
    assert manager.post("/api/admin/orgs", json={"name": "새 기관"}).status_code == 403
    assert manager.post(f"/api/admin/users/{seed['lab-user']}/reset-password").status_code == 404
    assert manager.patch(f"/api/admin/users/{seed['admin']}", json={"is_active": False}).status_code == 404
    assert manager.patch(f"/api/admin/users/{seed['hosp-user']}", json={"role": "manager"}).status_code == 403
    member = as_user("hosp-user")
    assert member.get("/api/admin/users").status_code == 403


def test_deactivation_and_resets_take_effect_immediately(as_user, seed):
    manager, user = as_user("hosp-manager"), as_user("hosp-user")
    assert user.get("/api/patients").status_code == 200
    reset = manager.post(f"/api/admin/users/{seed['hosp-user']}/reset-password")
    assert reset.status_code == 200 and user.get("/api/patients").status_code == 401
    assert Api().login("hosp-user", PASSWORD).status_code == 401
    again = Api()
    assert again.login("hosp-user", reset.json()["temporary_password"]).json()["todo"] == ["change_password"]

    assert manager.patch(f"/api/admin/users/{seed['hosp-user2']}", json={"is_active": False}).status_code == 200
    assert Api().login("hosp-user2").status_code == 401


def test_every_data_api_needs_login(seed):
    client = TestClient(app)
    for path in ("/api/patients", "/api/dashboard", "/api/services", "/api/records/x", "/api/patients/x",
                 "/api/admin/users", "/api/admin/orgs", "/api/admin/audit", "/api/admin/stats", "/api/intake/overview",
                 "/api/intake/mine"):
        assert client.get(path).status_code == 401, path


# 테이블 구조
def test_migrations_build_the_same_tables_as_the_models(tmp_path):
    from app import db as appdb
    from app.cli import migrate

    engine = appdb.configure(f"sqlite:///{(tmp_path / 'migrated.db').as_posix()}")
    migrate()
    inspector = inspect(engine)
    for table in Base.metadata.sorted_tables:
        migrated = {column["name"] for column in inspector.get_columns(table.name)}
        assert migrated == {column.name for column in table.columns}, table.name
    assert set(inspector.get_table_names()) == {t.name for t in Base.metadata.sorted_tables} | {"alembic_version"}
    with SessionLocal() as db:
        assert db.scalar(select(Patient)) is None


def test_dev_only_accounts_stay_on_this_pc(tmp_path, monkeypatch):
    from app import cli
    from app.security import password_problems

    for username, password in (cli.DEV_MASTER, cli.DEV_PHARMACIST):
        assert password_problems(password, username)
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("SECRET_KEY", "k" * 48)
    monkeypatch.setenv("DATA_KEY", "x7Jc2m0u0vJm0m3Jr3n1mYw4S1w8Fq7k9Lw2u5b8c1E=")
    get_settings.cache_clear()
    try:
        with pytest.raises(SystemExit):
            cli.dev_setup()
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()
