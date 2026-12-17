"""배포 구성 전 과정 시험 (app 컨테이너 안에서 실행)"""
import http.cookiejar, json, os, sys, urllib.request, urllib.error
import pyotp

BASE = "http://caddy"
jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
csrf = ""

def call(method, path, body=None, expect=200):
    data = json.dumps(body or {}).encode() if method != "GET" else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
        req.add_header("X-CSRF-Token", csrf)
    try:
        with opener.open(req, timeout=15) as res:
            status, raw, headers = res.status, res.read(), res.headers
    except urllib.error.HTTPError as e:
        status, raw, headers = e.code, e.read(), e.headers
    ctype = headers.get("Content-Type", "")
    out = json.loads(raw) if "json" in ctype else raw.decode("utf-8", "replace")
    assert status == expect, f"{method} {path}: {status} {str(out)[:300]}"
    return out, headers

def step(name): print("OK ", name, flush=True)

temp_pw = os.environ["TEMP_PW"]
new_pw = "Deploy-Check-" + os.urandom(6).hex()

# 1) 공개 화면
out, headers = call("GET", "/")
assert '<div id="root">' in out; step("첫 화면(HTML)")
assert headers.get("Content-Security-Policy", "").startswith("default-src 'self'"), headers.get("Content-Security-Policy")
assert "Server" not in headers or headers.get("Server") in (None, ""), headers.get("Server")
step("보안 헤더(CSP), 서버 이름 숨김")
me, _ = call("GET", "/api/auth/me")
assert me["user"] is None and me["public_site"] and me["public_apply"] and me["allow_signup"] and me["require_2fa"], me
step("설정: 공개 화면·신청서·가입 신청 켜짐, OTP 필수")
home, _ = call("GET", "/api/public/home"); assert len(home["regions"]) == 16; step("공개 홈 자료 (16개 시·도)")
drugs, _ = call("GET", "/api/risk/drugs"); assert len(drugs["drugs"]) > 250; step("약 이름 사전")
res, _ = call("POST", "/api/risk/predict", {"patient": {"age": 76, "sex": "M", "hx_aki": True}})
with_params = res["results"][0]["status"] == "ok"
assert not with_params or isinstance(res["results"][0]["score"], (int, float))
step("방문자 위해 계산" if with_params else "방문자 위해 계산 (계수 없는 구성: 모델 준비 중)")
book, _ = call("GET", "/api/drs/ingredients"); assert len(book["ingredients"]) > 900 and "terms" in book["ingredients"][0]
drs, _ = call("POST", "/api/drs/score", {"age": 78, "sex": "F", "meds": [{"keys": ["warfarin"]}, {"keys": ["naproxen"]}, {"keys": ["celecoxib"]}]})
assert drs["eligible"] == with_params, drs
if with_params:
    harms = {h["id"]: h for h in drs["harms"]}
    assert harms["bleed"]["status"] == "ok" and harms["fall"]["status"] == "reference" and "total" not in harms["fall"] and drs["ddi"], harms
step("약물 위해 점수 (성분 사전, 점수 계산)" if with_params else "약물 위해 점수 (점수표 없는 구성: 계산 안 함)")
for path in ("/api/patients", "/api/intake/overview", "/api/admin/stats", "/api/admin/users"):
    call("GET", path, expect=401)
step("로그인 없이는 환자·신청 목록·관리 차단 (401)")

# 2) 신청 → 조회
opts, _ = call("GET", "/api/intake/options")
apply = {"applicant": opts["applicants"][0]["value"], "name": "가상 시험자", "phone": "010-0000-7788", "sido": "seoul",
         "sigungu": "관악구", "sex": "F", "age_band": opts["age_bands"][2]["value"], "med_band": opts["med_bands"][2]["value"],
         "reasons": [opts["reasons"][0]["value"]], "note": "", "consent": True, "website": ""}
made, _ = call("POST", "/api/intake/apply", apply, expect=201)
seen, _ = call("POST", "/api/intake/track", {"name": "가상 시험자", "phone": "010-0000-7788"})
assert seen["requests"][0]["receipt"] == made["receipt"] and seen["requests"][0]["status"] == "open"
step("신청서 접수, 이름·연락처로 신청 조회")
call("POST", "/api/auth/signup", {"username": "e2e.pharm." + os.urandom(3).hex(), "display_name": "가상 약사", "affiliation": "가상 약국",
                                   "license": "90001", "password": "E2e-Signup-" + os.urandom(4).hex()}, expect=201)
step("약사 가입 신청 (면허번호 포함)")

login, _ = call("POST", "/api/auth/login", {"username": os.environ["ADMIN"], "password": temp_pw})
csrf = login["csrf"]; assert "change_password" in login["todo"], login.get("todo"); step("임시 비밀번호 로그인 → 변경 요구")
call("GET", "/api/patients", expect=403); step("설정을 마치기 전에는 환자 화면 차단 (403)")
after, _ = call("POST", "/api/auth/password", {"current_password": temp_pw, "new_password": new_pw})
csrf = after.get("csrf", csrf); assert "enroll_totp" in after["todo"], after.get("todo"); step("비밀번호 변경 → OTP 등록 요구")
setup, _ = call("POST", "/api/auth/totp/setup")
secret = setup.get("secret") or setup["uri"].split("secret=")[1].split("&")[0]
done, _ = call("POST", "/api/auth/totp/enable", {"code": pyotp.TOTP(secret).now()})
csrf = done.get("csrf", csrf); assert not done.get("todo"), done.get("todo"); step("OTP 등록 완료")

dash, _ = call("GET", "/api/dashboard"); step(f"업무 홈 (환자 {dash['stats']['patients']}명)")
p, _ = call("POST", "/api/patients", {"code": "배포시험-1", "sex": "M", "birth_year": 1948, "ward": "시험"}, expect=201)
call("POST", f"/api/patients/{p['id']}/medications", {"name": "아픽사반", "dose": "5 mg"}, expect=201)
call("POST", f"/api/patients/{p['id']}/records", {"service": "risk", "inputs": {"age": 78, "sex": "M", "hx_aki": True}}, expect=201 if with_params else 422)
import datetime
call("POST", f"/api/patients/{p['id']}/records", {"service": "consult", "inputs": {"date": datetime.date.today().isoformat(), "mode": "phone", "problems": [], "content": "배포 구성 시험용 가상 기록입니다."}}, expect=201)
full, _ = call("GET", f"/api/patients/{p['id']}")
assert len(full["records"]) == (2 if with_params else 1) and len(full["medications"]) == 1 and full["code"] == "배포시험-1"
step("환자 등록(한글 번호 암호화 저장), 복용약, 위해 평가·상담 기록 저장")
waiting, _ = call("GET", "/api/intake/requests?sido=seoul")
rid = next(r["id"] for r in waiting["requests"])
call("POST", f"/api/intake/requests/{rid}/claim"); mine, _ = call("GET", "/api/intake/mine")
assert any(r.get("name") and r.get("phone") for r in mine["requests"]); step("신청 담당 → 이름·연락처 열람")
listed, _ = call("GET", "/api/cases")
example, _ = call("GET", f"/api/cases/{listed['cases'][0]['id']}")
assert listed["cases"][0]["med_before"] is not None and example["meds"] and example["course"] and example["conditions"], example["title"]
case, _ = call("POST", "/api/cases", {
    "title": "배포 구성 시험용 사례", "setting": "pharmacy", "age_band": "70s", "sex": "F", "problems": ["ddi"], "scope": "org",
    "situation": "배포 구성 시험용으로 적은 가상 상황입니다.", "intervention": "배포 구성 시험용으로 적은 가상 중재입니다.",
    "meds": [{"name": "가상약", "before": "10 mg 1일 1회", "after": "", "change": "stop"}],
    "labs": [{"name": "칼륨", "before": "3.3 mEq/L", "after": "4.0 mEq/L"}], "course": [{"when": "1주 뒤", "text": "중단"}],
    "deidentified": True}, expect=201)
saved, _ = call("GET", f"/api/cases/{case['id']}")
assert (saved["med_before"], saved["med_after"]) == (1, 0) and saved["meds"][0]["change_label"] == "중단" and saved["labs"][0]["after"] == "4.0 mEq/L"
call("DELETE", f"/api/cases/{case['id']}")
step("사례: 예시 사례의 약물 변화·경과, 표가 있는 사례 등록·삭제")
stats, _ = call("GET", "/api/admin/stats"); audit, _ = call("GET", "/api/admin/audit")
assert stats["monthly"][-1]["applied"] >= 1 and len(audit.get("rows", audit.get("logs", audit.get("items", [])))) > 5, list(audit)
step("통계, 접속기록")
call("POST", "/api/auth/logout"); call("GET", "/api/patients", expect=401); step("로그아웃 후 차단")
print("ALL PASSED")
