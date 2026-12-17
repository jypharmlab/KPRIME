"""공개 화면, 신청 조회, 공지, 복용약, 상담 기록, 통계"""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app import ratelimit
from app.config import get_settings
from app.main import app

from .conftest import Api
from .test_services import APPLY, CASE


@pytest.fixture(autouse=True)
def fresh_limits():
    ratelimit.reset()


def _visitor() -> TestClient:
    return TestClient(app)


def _apply(**changes) -> str:
    res = _visitor().post("/api/intake/apply", json={**APPLY, **changes})
    assert res.status_code == 201, res.text
    return res.json()["receipt"]


# 공개 홈
def test_public_home_shows_counts_but_no_personal_data(as_user):
    _apply()
    hosp = as_user("hosp-user")
    hosp.post("/api/cases", json={**CASE, "scope": "public"})
    hosp.post("/api/cases", json={**CASE, "title": "회원에게만 보이는 사례", "scope": "members"})
    as_user("admin").post("/api/notices", json={"title": "공개 공지", "body": "누구나 보는 글", "is_public": True, "pinned": False})
    as_user("admin").post("/api/notices", json={"title": "회원 공지", "body": "회원만 보는 글", "is_public": False, "pinned": True})

    home = _visitor().get("/api/public/home")
    data = home.json()
    assert home.status_code == 200 and data["stats"]["open"] == 1 and data["stats"]["orgs"] == 2
    seoul = next(r for r in data["regions"] if r["id"] == "seoul")
    assert seoul["open"] == 1 and seoul["sigungu"] == [{"name": "관악구", "open": 1}]
    assert [n["title"] for n in data["notices"]] == ["공개 공지"]
    assert [c["title"] for c in data["cases"]] == [CASE["title"]]
    text = home.text
    assert "김가상" not in text and "01012345678" not in text and "오전에만" not in text

    assert _visitor().get("/api/intake/regions").json()["regions"][0]["id"] == "incheon"
    assert [n["title"] for n in hosp.get("/api/notices").json()["notices"]] == ["회원 공지", "공개 공지"]
    public_case = data["cases"][0]["id"]
    seen = _visitor().get(f"/api/cases/{public_case}").json()
    assert seen["can_edit"] is False and seen["author"] == "" and seen["org"] == "가나병원"


def test_public_site_can_be_switched_off(seed, monkeypatch):
    monkeypatch.setenv("PUBLIC_SITE", "0")
    get_settings.cache_clear()
    try:
        for path in ("/api/public/home", "/api/intake/regions", "/api/notices", "/api/cases", "/api/risk/catalog"):
            assert _visitor().get(path).status_code == 401, path
        assert _visitor().get("/api/auth/me").json()["public_site"] is False
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


# 신청 조회·취소
def test_applicant_tracks_and_cancels_with_name_and_phone(as_user):
    receipt = _apply()
    client = _visitor()
    who = {"name": APPLY["name"], "phone": APPLY["phone"]}
    wrong_phone = client.post("/api/intake/track", json={**who, "phone": "010-0000-0000"})
    wrong_name = client.post("/api/intake/track", json={**who, "name": "다른사람"})
    assert wrong_phone.status_code == wrong_name.status_code == 404 and wrong_phone.json() == wrong_name.json()
    assert client.post("/api/intake/track", json={"phone": APPLY["phone"]}).status_code == 404

    spaced = {"name": " ".join(APPLY["name"]), "phone": APPLY["phone"].replace("-", "")}
    seen = client.post("/api/intake/track", json=spaced).json()["requests"]
    assert len(seen) == 1 and seen[0]["receipt"] == receipt and seen[0]["status"] == "open"
    assert seen[0]["region"] == "서울특별시 관악구" and seen[0]["assigned_org"] == "" and seen[0]["can_cancel"]

    hosp = as_user("hosp-user")
    rid = hosp.get("/api/intake/requests?sido=seoul").json()["requests"][0]["id"]
    hosp.post(f"/api/intake/requests/{rid}/claim")
    seen = client.post("/api/intake/track", json=who).json()["requests"][0]
    assert seen["status"] == "assigned" and seen["assigned_org"] == "가나병원"
    assert "약사" not in str(seen)

    assert client.post("/api/intake/cancel", json=who).status_code == 404
    assert client.post("/api/intake/cancel", json={**who, "name": "다른사람", "receipt": receipt}).status_code == 404
    done = client.post("/api/intake/cancel", json={**who, "receipt": receipt})
    assert done.status_code == 200 and done.json()["status"] == "cancelled" and done.json()["can_cancel"] is False
    assert client.post("/api/intake/cancel", json={**who, "receipt": receipt}).status_code == 409
    assert hosp.get("/api/intake/overview").json()["totals"] == {"open": 0, "assigned": 0, "done": 0}
    assert hosp.get(f"/api/intake/requests/{rid}").json()["status"] == "cancelled"
    assert hosp.post(f"/api/intake/requests/{rid}/complete", json={}).status_code == 409

    again = _apply()
    both = client.post("/api/intake/track", json=who).json()["requests"]
    assert [(r["receipt"], r["status"]) for r in both] == [(again, "open"), (receipt, "cancelled")]


def test_tracking_is_rate_limited():
    for _ in range(10):
        _visitor().post("/api/intake/track", json={"name": "아무개", "phone": "010-0000-0000"})
    assert _visitor().post("/api/intake/track", json={"name": "아무개", "phone": "010-0000-0000"}).status_code == 429


# 공지
def test_only_admin_writes_notices(as_user):
    admin, member = as_user("admin"), as_user("hosp-user")
    body = {"title": "점검 안내", "body": "토요일 02시에 점검합니다.", "is_public": True, "pinned": False}
    assert member.post("/api/notices", json=body).status_code == 403
    assert admin.post("/api/notices", json={**body, "title": ""}).status_code == 422
    made = admin.post("/api/notices", json=body).json()
    assert _visitor().get(f"/api/notices/{made['id']}").json()["body"] == body["body"]
    assert admin.patch(f"/api/notices/{made['id']}", json={**body, "is_public": False}).status_code == 200
    assert _visitor().get(f"/api/notices/{made['id']}").status_code == 404
    assert member.get(f"/api/notices/{made['id']}").status_code == 200
    assert admin.delete(f"/api/notices/{made['id']}").status_code == 200
    assert member.get("/api/notices").json()["notices"] == []


# 복용약
def test_medication_list_add_stop_delete(as_user):
    hosp, lab = as_user("hosp-user"), as_user("lab-user")
    patient = hosp.post("/api/patients", json={"code": "P-1", "sex": "F"}).json()
    med = {"name": "아픽사반", "dose": "5 mg", "frequency": "1일 2회", "purpose": "심방세동", "prescriber": "순환기내과"}
    a = hosp.post(f"/api/patients/{patient['id']}/medications", json=med)
    b = hosp.post(f"/api/patients/{patient['id']}/medications", json={"name": "나프록센"})
    assert a.status_code == b.status_code == 201
    assert hosp.post(f"/api/patients/{patient['id']}/medications", json={"dose": "1정"}).status_code == 422
    assert lab.post(f"/api/patients/{patient['id']}/medications", json=med).status_code == 404
    assert lab.patch(f"/api/medications/{a.json()['id']}", json={"dose": "2.5 mg"}).status_code == 404

    stopped = hosp.patch(f"/api/medications/{b.json()['id']}", json={"is_active": False, "note": "위장 장애로 중단"})
    assert stopped.json()["is_active"] is False and stopped.json()["stopped_at"]
    meds = hosp.get(f"/api/patients/{patient['id']}").json()["medications"]
    assert [(m["name"], m["is_active"]) for m in meds] == [("아픽사반", True), ("나프록센", False)]
    assert hosp.delete(f"/api/medications/{b.json()['id']}").status_code == 200
    assert len(hosp.get(f"/api/patients/{patient['id']}").json()["medications"]) == 1


# 상담 기록
def test_consultation_is_kept_as_a_patient_record_with_next_visit(as_user):
    hosp = as_user("hosp-user")
    patient = hosp.post("/api/patients", json={"code": "P-1", "sex": "F", "birth_year": 1950}).json()
    hosp.post(f"/api/patients/{patient['id']}/records", json={"service": "risk", "inputs": {"age": 76, "sex": "F", "hx_aki": True}})
    today, soon = date.today().isoformat(), (date.today() + timedelta(days=7)).isoformat()
    visit = {"date": today, "mode": "visit", "problems": ["ddi"], "content": "약 봉투를 모아 확인함.", "plan": "처방의에게 의견 전달", "next_date": soon}

    bad = hosp.post(f"/api/patients/{patient['id']}/records", json={"service": "consult", "inputs": {"date": "2026-13-40", "mode": "x", "content": ""}})
    assert bad.status_code == 422 and len(bad.json()["detail"]) == 3
    saved = hosp.post(f"/api/patients/{patient['id']}/records", json={"service": "consult", "inputs": visit})
    assert saved.status_code == 201 and saved.json()["service_title"] == "상담 기록"
    assert saved.json()["summary"]["text"].startswith("방문 · 약 봉투") and saved.json()["summary"]["problems"] == ["약물 상호작용"]

    row = hosp.get("/api/patients").json()["patients"][0]
    assert row["latest"]["service"] == "consult" and row["risk"]["summary"]["top_level"] == "high"
    dash = hosp.get("/api/dashboard").json()
    assert dash["stats"]["high_patients"] == 1
    assert dash["upcoming"] == [{"date": soon, "patient_id": patient["id"], "code": "P-1", "record_id": saved.json()["id"]}]
    assert [s["id"] for s in dash["services"]] == ["intake", "risk", "cases"]
    full = hosp.get(f"/api/records/{saved.json()['id']}").json()
    assert full["inputs"]["plan"] == visit["plan"] and full["results"]["mode_label"] == "방문"


# 통계
def test_stats_by_month_and_organization(as_user):
    _apply()
    _apply(phone="010-7777-0000")
    hosp = as_user("hosp-user")
    rid = hosp.get("/api/intake/requests?sido=seoul").json()["requests"][0]["id"]
    hosp.post(f"/api/intake/requests/{rid}/claim")
    hosp.post(f"/api/intake/requests/{rid}/complete", json={})

    assert hosp.get("/api/admin/stats").status_code == 403
    data = as_user("admin").get("/api/admin/stats").json()
    assert len(data["monthly"]) == 6 and data["monthly"][-1]["applied"] == 2 and data["monthly"][-1]["done"] == 1
    assert {o["name"]: o["done"] for o in data["orgs"]} == {"연구실": 0, "가나병원": 1}
    mine = as_user("hosp-manager").get("/api/admin/stats").json()
    assert [o["name"] for o in mine["orgs"]] == ["가나병원"]
