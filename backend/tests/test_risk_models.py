"""예측모델 계산"""
import math

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.risk.models import MODELS

BY_ID = {m.id: m for m in MODELS}


def run(model_id, **patient):
    return BY_ID[model_id].run(patient)


# 계수는 매개변수 파일에서 온다 (테스트는 fake_parameters.json 의 가짜 값을 쓴다)
def test_scores_come_from_the_parameter_file():
    k = BY_ID["aki_older"].k["points"]
    r = run("aki_older", age=76, sex="M", hx_aki=True)
    assert r.score == k["age_75"] + k["male"] + k["hx_aki"] and r.risk_level == "high"
    assert [f.label for f in r.factors] == ["75세 이상", "남성", "급성 신손상 병력"]
    assert run("aki_older", age=66, sex="F").score == 0
    assert run("aki_older", age=60, sex="F").status == "not_applicable"
    assert run("aki_older", age=80, sex="F", aki_recent=True).status == "not_applicable"
    k = BY_ID["cancer_ed"].k["points"]
    r = run("cancer_ed", age=70, sex="F", antineoplastic=True, n_cns_drugs=3, n_medications=10, opioid_regular=True)
    assert r.score == k["cns_3"] + k["opioid_no_laxative"] + k["meds_10"]
    assert run("cancer_ed", age=70, sex="F", antineoplastic=True, n_cns_drugs=0, n_medications=1, opioid_regular=True, laxative=True).score == 0


def test_models_are_unavailable_without_the_parameter_file(api, monkeypatch, tmp_path):
    from app import params
    from app.services.drs import engine
    from app.services.risk import service

    def reload():
        params.load.cache_clear()
        service.catalog.cache_clear()
        service.engine_version.cache_clear()
        engine._ddi_index.cache_clear()

    monkeypatch.setenv("PARAMS_FILE", str(tmp_path / "none.json"))
    reload()
    try:
        models = api.get("/api/risk/catalog").json()["models"]
        assert not any(m["available"] for m in models) and all(m["unavailable_reason"] for m in models)
        assert all(m["bands"] == [] and m["score_max"] is None for m in models)
        results = api.post("/api/risk/predict", json={"patient": {"age": 76, "sex": "M", "hx_aki": True}}).json()["results"]
        assert {r["status"] for r in results} == {"unavailable"} and all(r["score"] is None for r in results)
        drs = api.post("/api/drs/score", json={"age": 78, "sex": "F", "meds": [{"keys": ["warfarin"]}]}).json()
        assert drs == {"eligible": False, "reason": params.MISSING}
        assert len(api.get("/api/drs/ingredients").json()["ingredients"]) > 900
    finally:
        monkeypatch.undo()
        reload()


# VTE
def _vte(**extra):
    base = dict(age=70, sex="M", vte=True, oral_anticoagulant=True, vte_type="dvt", oac_type="apixaban",
                oac_duration_months=6, oac_pdc="good")
    base.update(extra)
    return base


def _p(eta):
    return 1 / (1 + math.exp(-eta))


def _eta(model_id, **extra):
    from app.services.risk.fields import derive
    return BY_ID[model_id].eta(derive(_vte(**extra)))


def test_vte_duration_capped_at_two_years():
    assert _eta("vte_recur_on", oac_duration_months=60) == pytest.approx(_eta("vte_recur_on", oac_duration_months=24))


def test_vte_is_withheld_until_calibration_is_supplied():
    for model_id in ("vte_recur_on", "vte_bleed_on", "vte_recur_off"):
        r = run(model_id, **_vte())
        assert r.status == "unavailable" and r.probability is None and not r.factors
        assert BY_ID[model_id].describe()["available"] is False


def test_vte_runs_once_calibration_is_supplied(monkeypatch):
    model = BY_ID["vte_recur_on"]
    monkeypatch.setattr(type(model), "calibration", (1.0, 0.0))
    r = model.run(_vte(oac_duration_months=60))
    assert r.status == "ok" and r.notes
    assert r.probability == pytest.approx(_p(_eta("vte_recur_on", oac_duration_months=24)))
    assert model.run(_vte(oac_duration_months=1)).notes
    assert model.run(_vte(cancer=True)).status == "not_applicable"
    assert model.run(dict(age=70, sex="M", vte=True, oral_anticoagulant=True)).status == "missing_input"
    monkeypatch.setattr(type(model), "calibration", (0.5, -2.0))
    assert model.run(_vte()).probability == pytest.approx(_p(0.5 * _eta("vte_recur_on") - 2.0))


# 공통
def test_afib_models_are_marked_unavailable():
    assert run("af_te", age=70, sex="M", af=True, oral_anticoagulant=True).status == "unavailable"


def test_every_model_field_exists_in_catalog():
    from app.services.risk.fields import FIELDS
    for m in MODELS:
        for key in (*m.fields, *m.required, *m.requires):
            assert key in FIELDS, f"{m.id}: {key}"
        for key in m.requires:
            assert FIELDS[key].type == "bool", f"{m.id}: 적용 조건 {key}는 예/아니오 항목이어야 함"
        assert bool(m.requires) == bool(m.requires_text), m.id


def test_models_apply_from_diseases_and_drugs_without_choosing_a_tool():
    from app.services.risk.fields import FIELDS
    assert not any(key.startswith("ctx_") for key in FIELDS)
    r = run("nsaid_gi", age=70, sex="F", nsaid=True)
    assert r.status == "not_applicable" and r.unmet == ["nsaid_long"]
    assert r.reasons == ["NSAID를 30일 넘게 사용 중인 환자 대상"]
    r = run("nsaid_gi", age=70, sex="F")
    assert r.unmet == ["nsaid", "nsaid_long"]
    r = run("nsaid_gi", age=70, sex="F", nsaid=True, nsaid_long=True)
    assert r.status == "missing_input" and r.missing == ["nsaid_type"]
    r = run("cancer_ed", age=50, sex="F")
    assert r.unmet == ["age", "antineoplastic"] and len(r.reasons) == 2
    base = dict(age=70, sex="F", nsaid=True, nsaid_long=True, nsaid_type="cox2")
    assert run("nsaid_gi", **base).score == 0
    assert run("nsaid_gi", **base, antineoplastic=True).score == 1


def test_follow_up_questions_hang_off_a_yes_no_item():
    from app.services.risk.fields import FIELDS, FIELD_LIST
    for f in FIELD_LIST:
        if not f.parent:
            continue
        parent = FIELDS[f.parent]
        assert parent.type == "bool" and not parent.parent and parent.section == f.section, f.id


def test_score_range_is_reachable():
    r = run("aki_older", age=80, sex="M", hx_aki=True, cerebrovascular=True, dementia=True, uti=True,
            beta_blocker=True, aminoglycoside=True, ppi=True, contrast_iodinated="high", raasi=True,
            nsaid=True, diuretic_loop=True, diuretic_thiazide=True, diuretic_k_sparing=True)
    assert r.score == BY_ID["aki_older"].score_range[1]
    r = run("nsaid_gi", age=90, sex="M", nsaid=True, nsaid_long=True, nsaid_type="nonselective",
            nsaid_high_dose=True, oral_anticoagulant=True, antiplatelet="dual", glucocorticoid=True,
            ssri=True, lmwh=True, bisphosphonate=True, bleed_gi=True, renal_severe=True,
            cirrhosis=True, cancer=True)
    assert r.score == BY_ID["nsaid_gi"].score_range[1]
    r = run("nsaid_gi", age=70, sex="F", nsaid=True, nsaid_long=True, nsaid_type="cox2", ppi=True, h2ra=True)
    assert r.score == BY_ID["nsaid_gi"].score_range[0]
    r = run("cancer_ed", age=70, sex="F", antineoplastic=True, ed_visit_3m=True, lung_cancer=True, af=True, bleed_gi=True, cci_gt6=True,
            antineoplastic_initiation=True, antineoplastic_cytotoxic=True, chemo_ddi=True, n_cns_drugs=3, opioid_regular=True,
            megestrol=True, n_medications=10)
    assert r.score == BY_ID["cancer_ed"].score_range[1]


def test_bands_cover_score_range_without_gaps():
    for m in MODELS:
        if not m.bands:
            continue
        low, high = m.score_range
        assert m.bands[0].min == low and m.bands[-1].max is None and m.bands[-1].min <= high, m.id
        for a, b in zip(m.bands, m.bands[1:]):
            assert a.max + 1 == b.min, m.id


def test_field_groups_are_contiguous():
    from app.services.risk.fields import FIELD_LIST, SECTIONS
    section_ids = {s for s, _, _ in SECTIONS}
    seen: list[tuple[str, str, str]] = []
    for f in FIELD_LIST:
        assert f.section in section_ids, f.id
        key = (f.section, f.parent, f.group)
        if not seen or seen[-1] != key:
            assert key not in seen, f"{f.id}: '{f.group}' 묶음이 떨어져 있음"
            seen.append(key)


def test_api_predict_and_validation(api):
    cat = api.get("/api/risk/catalog").json()
    assert len(cat["models"]) == len(MODELS) and cat["fields"] and cat["engine_version"]
    res = api.post("/api/risk/predict", json={"patient": {"age": 76, "sex": "M", "hx_aki": True}})
    assert res.status_code == 200
    aki = next(r for r in res.json()["results"] if r["id"] == "aki_older")
    assert aki["score"] == 12 and aki["risk_level"] == "high"
    bad = api.post("/api/risk/predict", json={"patient": {"age": 300, "sex": "X"}})
    assert bad.status_code == 422 and len(bad.json()["detail"]) == 2


def test_risk_calculation_is_open_to_visitors_unless_public_site_is_off(monkeypatch):
    from app.config import get_settings

    client = TestClient(app)
    assert client.get("/api/risk/catalog").status_code == 200
    res = client.post("/api/risk/predict", json={"patient": {"age": 76, "sex": "M", "hx_aki": True}})
    assert res.status_code == 200 and res.json()["results"][0]["score"] == 12
    monkeypatch.setenv("PUBLIC_SITE", "0")
    get_settings.cache_clear()
    try:
        assert client.get("/api/risk/catalog").status_code == 401
        assert client.post("/api/risk/predict", json={"patient": {"age": 76, "sex": "M"}}).status_code == 401
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


# 서버 공통
def test_health_endpoint():
    res = TestClient(app).get("/api/health")
    assert res.status_code == 200 and res.json() == {"status": "ok", "services": 5}


def test_api_responses_are_not_cached_and_carry_security_headers(api):
    res = api.post("/api/risk/predict", json={"patient": {"age": 70, "sex": "F"}})
    assert res.headers["cache-control"] == "no-store"
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in res.headers["content-security-policy"]
    for path in ("/api/docs", "/api/openapi.json"):
        assert TestClient(app).get(path).status_code == 404, path


@pytest.mark.parametrize("patient", [
    {"age": 70, "sex": ["M"]},
    {"age": 70, "sex": {"a": 1}},
    {"age": float("nan"), "sex": "M"},
    {"age": float("inf"), "sex": "M"},
    {"age": 10 ** 400, "sex": "M"},
    {"age": 70.5, "sex": "M"},
    {"age": "70", "sex": "M"},
    {"age": True, "sex": "M"},
    {"age": 70, "sex": "M", "hx_aki": "yes"},
    {"age": 70, "sex": "M", "antineoplastic": True, "n_cns_drugs": float("nan"), "n_medications": 3},
])
def test_malformed_values_are_rejected_not_crashed(api, patient):
    import json
    body = json.dumps({"patient": patient})
    res = api.post("/api/risk/predict", content=body, headers={"Content-Type": "application/json"})
    assert res.status_code == 422 and all(isinstance(m, str) for m in res.json()["detail"])


@pytest.mark.parametrize("body", ['{"patient": NaN}', "NaN", '{"patient": [1, 2]}', "{}", "[]", "{oops", '"x"'])
def test_invalid_request_shape_does_not_echo_input(api, body):
    res = api.post("/api/risk/predict", content=body, headers={"Content-Type": "application/json"})
    assert res.status_code == 422 and res.json() == {"detail": ["요청 형식이 올바르지 않습니다."]}


def test_request_without_declared_size_is_rejected(api):
    def chunks():
        yield b'{"patient": {"age": 70, "sex": "F"}}'
    res = api.post("/api/risk/predict", content=chunks(), headers={"Content-Type": "application/json"})
    assert res.status_code == 411


def test_oversized_request_is_rejected(api):
    from app.main import MAX_BODY_BYTES
    body = {"patient": {"age": 70, "sex": "F", "padding": "x" * (MAX_BODY_BYTES + 1)}}
    assert api.post("/api/risk/predict", json=body).status_code == 413


def test_static_files_and_screen_addresses():
    from app.main import _DIST
    if not _DIST.is_dir():
        pytest.skip("화면이 빌드되어 있지 않음")
    client = TestClient(app)
    assert client.get("/").headers["cache-control"] == "no-cache"
    asset = next(p for p in (_DIST / "assets").iterdir() if p.suffix == ".js")
    res = client.get(f"/assets/{asset.name}")
    assert res.status_code == 200 and "immutable" in res.headers["cache-control"]
    deep = client.get("/patients/abc123")
    assert deep.status_code == 200 and '<div id="root">' in deep.text
    assert client.get("/api/no-such-thing").status_code == 404
    assert client.get("/assets/no-such-file.js").status_code == 404


# 약 이름 사전
def test_drug_dictionary_points_at_real_fields_and_values():
    from app.services.risk import drugs

    assert drugs.problems() == []
    by_name = {d.name: d for d in drugs.DRUGS}
    assert dict(by_name["아픽사반"].sets) == {"oral_anticoagulant": True, "oac_type": "apixaban"}
    assert dict(by_name["세레콕시브"].sets)["nsaid_type"] == "cox2" and by_name["세레콕시브"].systemic
    assert by_name["아스피린"].counts == ("antiplatelet",) and "플라빅스에이" in by_name["클로피도그렐"].terms
    assert dict(by_name["타목시펜"].sets) == {"antineoplastic": True, "hormonal_chemo": True}

    res = TestClient(app).get("/api/risk/drugs")
    data = res.json()
    assert res.status_code == 200 and len(data["drugs"]) == len(drugs.DRUGS) > 250
    assert data["count_rules"]["antiplatelet"]["values"] == ["single", "dual"] and "겔" in data["local_routes"]
