"""가입 신청, 신청·담당, 사례"""
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app import ratelimit
from app.config import get_settings
from app.db import SessionLocal, get_engine
from app.main import app
from app.platform.models import AuditLog
from app.services.intake.regions import SIDO

from .conftest import Api

APPLY = {
    "name": "김가상", "phone": "010-1234-5678", "sido": "seoul", "sigungu": "관악구", "applicant": "self", "sex": "F",
    "age_band": "70s", "med_band": "10p", "reasons": ["many", "overlap"], "note": "오전에만 통화 가능", "consent": True,
}
CASE = {
    "title": "항응고제와 NSAID 병용", "setting": "pharmacy", "age_band": "70s", "sex": "F", "problems": ["ddi"],
    "situation": "항응고제 복용 환자가 다른 의원에서 NSAID를 처방받았다.", "intervention": "처방의에게 변경을 제안했다.",
    "outcome": "진통제가 변경되었다.", "lesson": "", "scope": "members", "deidentified": True,
}


@pytest.fixture(autouse=True)
def fresh_limits():
    ratelimit.reset()


def _apply(**changes):
    return TestClient(app).post("/api/intake/apply", json={**APPLY, **changes})


# 지역 목록
def test_region_list_matches_the_map_drawn_on_screen():
    assert len({s.id for s in SIDO}) == len(SIDO) == 16
    assert all(s.sigungu and len(set(s.sigungu)) == len(s.sigungu) for s in SIDO)
    shapes = Path(__file__).resolve().parents[2] / "frontend" / "src" / "services" / "intake" / "mapShapes.ts"
    drawn = re.findall(r'\{ id: "([a-z-]+)", d: "M', shapes.read_text(encoding="utf-8"))
    assert sorted(drawn) == sorted(s.id for s in SIDO)


# 통합약물관리 신청
def test_public_application_and_validation(seed):
    options = TestClient(app).get("/api/intake/options").json()
    assert options["open"] is True and len(options["regions"]) == 16

    res = _apply()
    assert res.status_code == 201 and len(res.json()["receipt"]) == 8
    assert _apply().status_code == 409
    bad = _apply(phone="1234", sigungu="없는구", reasons=[], consent=False, name="")
    assert bad.status_code == 422 and len(bad.json()["detail"]) == 5
    with get_engine().connect() as connection:
        row = connection.execute(text("SELECT name_enc, phone_enc FROM care_requests")).one()
    assert "김가상" not in row.name_enc and "01012345678" not in row.phone_enc


def test_application_can_be_closed_and_is_rate_limited(seed, monkeypatch):
    for i in range(5):
        assert _apply(phone=f"010-1111-000{i}").status_code == 201
    assert _apply(phone="010-1111-0009").status_code == 429
    ratelimit.reset()
    monkeypatch.setenv("PUBLIC_APPLY", "0")
    get_settings.cache_clear()
    try:
        assert _apply(phone="010-2222-0000").status_code == 403
        assert TestClient(app).get("/api/intake/options").json()["open"] is False
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_bots_filling_the_hidden_field_are_dropped(seed):
    assert _apply(website="http://spam.example").status_code == 201
    with SessionLocal() as db:
        assert db.scalar(text("SELECT count(*) FROM care_requests")) == 0


def test_contact_is_hidden_until_claimed_and_only_one_pharmacist_gets_it(as_user):
    _apply()
    _apply(phone="010-9999-0000", sigungu="강남구", name="이가상")
    hosp, lab = as_user("hosp-user"), as_user("lab-user")
    assert TestClient(app).get("/api/intake/overview").status_code == 401

    view = hosp.get("/api/intake/overview").json()
    seoul = next(r for r in view["regions"] if r["id"] == "seoul")
    assert view["totals"] == {"open": 2, "assigned": 0, "done": 0} and seoul["open"] == 2
    assert {s["name"] for s in seoul["sigungu"]} == {"관악구", "강남구"}

    waiting = hosp.get("/api/intake/requests?sido=seoul&sigungu=관악구").json()["requests"]
    assert len(waiting) == 1
    item = waiting[0]
    assert {"name", "phone", "note", "receipt"}.isdisjoint(item)
    assert item["age_band"] == "70대" and item["reasons"] == ["먹는 약이 너무 많다", "겹치는 약이 있는지 알고 싶다"]
    assert {"name", "phone"}.isdisjoint(hosp.get(f"/api/intake/requests/{item['id']}").json())

    claimed = hosp.post(f"/api/intake/requests/{item['id']}/claim")
    assert claimed.status_code == 200 and claimed.json()["name"] == "김가상" and claimed.json()["phone"] == "01012345678"
    assert lab.post(f"/api/intake/requests/{item['id']}/claim").status_code == 409
    assert lab.get(f"/api/intake/requests/{item['id']}").status_code == 404
    assert lab.get("/api/intake/mine").json()["requests"] == []
    assert [r["name"] for r in as_user("hosp-manager").get("/api/intake/mine").json()["requests"]] == ["김가상"]
    assert hosp.get("/api/intake/overview").json()["mine"] == 1

    with SessionLocal() as db:
        actions = [row.action for row in db.scalars(select(AuditLog))]
        details = " ".join(str(row.detail) for row in db.scalars(select(AuditLog)))
    assert "request.claim" in actions and "request.view" not in actions[: actions.index("request.claim")]
    assert "김가상" not in details and "01012345678" not in details


def test_release_complete_and_link_to_patient(as_user):
    _apply()
    hosp, lab = as_user("hosp-user"), as_user("lab-user")
    rid = hosp.get("/api/intake/requests?sido=seoul").json()["requests"][0]["id"]
    hosp.post(f"/api/intake/requests/{rid}/claim")

    assert lab.post(f"/api/intake/requests/{rid}/release", json={}).status_code == 404
    assert hosp.post(f"/api/intake/requests/{rid}/release", json={"note": "거리가 멀어 방문 불가"}).status_code == 200
    assert hosp.get("/api/intake/overview").json()["totals"]["open"] == 1
    assert lab.post(f"/api/intake/requests/{rid}/claim").status_code == 200

    patient = lab.post("/api/patients", json={"code": "신청-0001", "sex": "F", "birth_year": 1950}).json()
    other = hosp.post("/api/patients", json={"code": "H-1", "sex": "F"}).json()
    assert lab.post(f"/api/intake/requests/{rid}/link", json={"patient_id": other["id"]}).status_code == 404
    linked = lab.post(f"/api/intake/requests/{rid}/link", json={"patient_id": patient["id"]})
    assert linked.json()["patient_id"] == patient["id"]

    done = lab.post(f"/api/intake/requests/{rid}/complete", json={"note": "상담 2회 완료"})
    assert done.status_code == 200 and done.json()["status"] == "done"
    assert lab.post(f"/api/intake/requests/{rid}/complete", json={}).status_code == 409
    assert lab.get("/api/intake/overview").json()["totals"] == {"open": 0, "assigned": 0, "done": 1}
    assert _apply().status_code == 201


# 사례
def test_cases_are_shared_across_organizations_or_kept_inside(as_user):
    hosp, lab = as_user("hosp-user"), as_user("lab-user")
    shared = hosp.post("/api/cases", json=CASE)
    private = hosp.post("/api/cases", json={**CASE, "title": "기관 내 사례 공유", "scope": "org"})
    assert shared.status_code == private.status_code == 201

    seen = lab.get("/api/cases").json()["cases"]
    assert [c["title"] for c in seen] == ["항응고제와 NSAID 병용"] and seen[0]["org"] == "가나병원"
    assert seen[0]["can_edit"] is False and seen[0]["problem_labels"] == ["약물 상호작용"]
    assert lab.get(f"/api/cases/{private.json()['id']}").status_code == 404
    assert len(hosp.get("/api/cases").json()["cases"]) == 2
    assert lab.get(f"/api/cases/{shared.json()['id']}").json()["intervention"] == CASE["intervention"]

    assert lab.patch(f"/api/cases/{shared.json()['id']}", json=CASE).status_code == 403
    assert lab.delete(f"/api/cases/{shared.json()['id']}").status_code == 403
    assert as_user("hosp-manager").patch(f"/api/cases/{shared.json()['id']}", json={**CASE, "title": "제목 수정함"}).status_code == 200
    assert hosp.delete(f"/api/cases/{shared.json()['id']}").status_code == 200
    assert lab.get("/api/cases").json()["cases"] == []


def test_case_filters_and_identifier_check(api):
    api.post("/api/cases", json=CASE)
    api.post("/api/cases", json={**CASE, "title": "수면제 중복 사례", "problems": ["dup", "pim"], "setting": "home"})
    titles = lambda query: [c["title"] for c in api.get(f"/api/cases{query}").json()["cases"]]  # noqa: E731
    assert titles("?problem=dup") == ["수면제 중복 사례"] and titles("?setting=pharmacy") == ["항응고제와 NSAID 병용"]
    assert titles("?q=수면제") == ["수면제 중복 사례"] and len(titles("?mine=true")) == 2

    leaked = api.post("/api/cases", json={**CASE, "situation": "환자 연락처 010-1234-5678 로 확인했다."})
    assert leaked.status_code == 422 and "전화번호" in leaked.json()["detail"][0]
    unchecked = api.post("/api/cases", json={**CASE, "deidentified": False})
    assert unchecked.status_code == 422
    assert api.post("/api/cases", json={"title": "x"}).status_code == 422
    assert TestClient(app).get("/api/cases").json()["cases"] == []


# 가입 신청
def test_signup_needs_admin_approval(as_user, seed):
    form = {"username": "new.pharm", "display_name": "새 약사", "affiliation": "다라약국", "license": "제 61234 호",
            "password": "Signup-pass-2026"}
    client = TestClient(app)
    assert client.post("/api/auth/signup", json={**form, "password": "short"}).status_code == 422
    for bad in ("", "면허 없음", "1234567", "0"):
        assert client.post("/api/auth/signup", json={**form, "license": bad}).status_code == 422, bad
    ratelimit.reset()
    assert client.post("/api/auth/signup", json=form).status_code == 201
    assert client.post("/api/auth/signup", json=form).status_code == 409
    assert client.post("/api/auth/signup", json={**form, "username": "hosp-user"}).status_code == 409
    assert Api().login("new.pharm", form["password"]).status_code == 401

    admin = as_user("admin")
    assert as_user("hosp-manager").get("/api/admin/signups").status_code == 403
    pending = admin.get("/api/admin/signups").json()["signups"]
    assert [p["affiliation"] for p in pending] == ["다라약국"] and "password_hash" not in pending[0]
    assert pending[0]["license"] == "61234" and pending[0]["license_duplicate"] is False
    with get_engine().connect() as connection:
        stored = connection.execute(text("select license_enc from signup_requests")).scalar_one()
    assert "61234" not in stored
    assert admin.post(f"/api/admin/signups/{pending[0]['id']}/approve", json={"role": "member"}).status_code == 422
    ok = admin.post(f"/api/admin/signups/{pending[0]['id']}/approve", json={"new_org_name": "다라약국", "role": "manager"})
    assert ok.status_code == 200 and admin.get("/api/admin/signups").json()["signups"] == []

    me = Api().login("new.pharm", form["password"]).json()
    assert me["user"]["org"]["name"] == "다라약국" and me["user"]["role"] == "manager" and me["todo"] == []
    assert me["user"]["license"] == "61234"
    listed = {u["username"]: u["license"] for u in admin.get("/api/admin/users").json()["users"]}
    assert listed["new.pharm"] == "61234" and listed["hosp-user"] == ""

    assert client.post("/api/auth/signup", json={**form, "username": "copy.cat", "license": "61234"}).status_code == 201
    assert admin.get("/api/admin/signups").json()["signups"][0]["license_duplicate"] is True


def test_signup_can_be_rejected_or_switched_off(as_user, monkeypatch):
    form = {"username": "nope", "display_name": "신청자", "affiliation": "어느 약국", "license": "50001", "password": "Signup-pass-2026"}
    assert TestClient(app).post("/api/auth/signup", json=form).status_code == 201
    admin = as_user("admin")
    signup_id = admin.get("/api/admin/signups").json()["signups"][0]["id"]
    assert admin.post(f"/api/admin/signups/{signup_id}/reject").status_code == 200
    assert admin.post(f"/api/admin/signups/{signup_id}/approve", json={"new_org_name": "어느 약국", "role": "member"}).status_code == 404
    assert Api().login("nope", form["password"]).status_code == 401

    monkeypatch.setenv("ALLOW_SIGNUP", "0")
    get_settings.cache_clear()
    try:
        assert TestClient(app).post("/api/auth/signup", json={**form, "username": "later"}).status_code == 403
        assert TestClient(app).get("/api/auth/me").json()["allow_signup"] is False
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_weak_dev_password_cannot_log_in_on_a_server(seed, monkeypatch):
    from app.platform.models import User
    from app.security import hash_password

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == "lab-user"))
        user.password_hash = hash_password("pharm")
        db.commit()
    assert Api().login("lab-user", "pharm").status_code == 200
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("REQUIRE_2FA", "0")
    get_settings.cache_clear()
    try:
        res = Api().login("lab-user", "pharm")
        assert res.status_code == 401 and "보안 규칙" in res.json()["detail"][0]
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_example_cases_pass_the_same_checks_as_real_ones(as_user):
    from app.demo_cases import DEMO_CASES

    hosp = as_user("hosp-user")
    assert len(DEMO_CASES) >= 8 and all(case["title"].startswith("[예시]") for case in DEMO_CASES)
    for case in DEMO_CASES:
        res = hosp.post("/api/cases", json={**case, "deidentified": True})
        assert res.status_code == 201, (case["title"], res.text)
        assert res.json()["problems"] == case["problems"]
    assert len(TestClient(app).get("/api/cases").json()["cases"]) == sum(c["scope"] == "public" for c in DEMO_CASES)


def test_case_tables_are_saved_counted_and_checked(api):
    body = {
        **CASE, "assessment": "항응고제와 NSAID 병용은 출혈 위험을 높인다.", "conditions": ["고혈압", " 심방세동 ", ""],
        "meds": [
            {"name": "나프록센", "before": "500 mg 1일 2회", "after": "", "change": "stop"},
            {"name": "아세트아미노펜", "before": "", "after": "650 mg 1일 3회", "change": "add"},
            {"name": "아픽사반", "before": "5 mg 1일 2회", "after": "5 mg 1일 2회", "change": "keep"},
            {"name": "", "before": "", "after": "", "change": "keep"},
        ],
        "labs": [{"name": "혈색소", "before": "11.1 g/dL", "after": "12.4 g/dL"}],
        "course": [{"when": "2주 뒤", "text": "진통제 변경"}],
    }
    created = api.post("/api/cases", json=body)
    assert created.status_code == 201, created.text
    assert (created.json()["med_before"], created.json()["med_after"]) == (2, 2)
    full = api.get(f"/api/cases/{created.json()['id']}").json()
    assert full["conditions"] == ["고혈압", "심방세동"]
    assert [m["change_label"] for m in full["meds"]] == ["중단", "추가", "유지"]
    assert full["labs"] == body["labs"] and full["course"] == body["course"] and full["assessment"] == body["assessment"]

    plain = api.post("/api/cases", json=CASE).json()
    assert plain["med_before"] is None and api.get(f"/api/cases/{plain['id']}").json()["meds"] == []
    assert [c["id"] for c in api.get("/api/cases?q=아세트아미노펜").json()["cases"]] == [created.json()["id"]]

    for wrong in (
        {"meds": [{"name": "나프록센", "before": "500 mg", "change": "delete"}]},
        {"meds": [{"name": "", "before": "500 mg", "change": "stop"}]},
        {"course": [{"when": "상담일", "text": "보호자 010-1234-5678 로 통화"}]},
        {"labs": [{"name": "혈색소", "before": "가" * 41}]},
        {"conditions": ["병"] * 13},
    ):
        assert api.post("/api/cases", json={**body, **wrong}).status_code == 422, wrong
    assert {o["value"] for o in api.get("/api/cases/options").json()["changes"]} >= {"keep", "stop", "add", "switch", "method"}


def test_example_cases_read_like_cases(seed):
    from app.demo_cases import DEMO_CASES
    from app.services.cases.service import CHANGES

    allowed = {value for value, _ in CHANGES}
    for case in DEMO_CASES:
        assert case["assessment"] and case["conditions"] and len(case["course"]) >= 3, case["title"]
        assert len(case["meds"]) >= 3 and {m["change"] for m in case["meds"]} <= allowed, case["title"]
        assert any(m["change"] != "keep" for m in case["meds"]), case["title"]


def test_a_case_filled_to_every_limit_still_fits_in_one_request(api):
    import json

    from app.main import MAX_BODY_BYTES

    body = {
        **CASE, "title": "가" * 120, "situation": "가" * 2000, "assessment": "가" * 2000, "intervention": "가" * 2000,
        "outcome": "가" * 2000, "lesson": "가" * 1000, "conditions": ["가" * 40] * 12,
        "meds": [{"name": "가" * 60, "before": "가" * 60, "after": "가" * 60, "change": "keep"}] * 30,
        "labs": [{"name": "가" * 40, "before": "가" * 40, "after": "가" * 40}] * 10,
        "course": [{"when": "가" * 20, "text": "가" * 300}] * 12,
    }
    size = len(json.dumps(body, ensure_ascii=False).encode())
    assert 60_000 < size < MAX_BODY_BYTES * 0.6, size
    assert api.post("/api/cases", json=body).status_code == 201
