"""약물 위해 점수 (fake_parameters.json 의 가짜 점수표 기준)"""
import pytest
from fastapi.testclient import TestClient

from app import ratelimit
from app.main import app
from app.services.drs import engine
from app.services.drs.engine import Med, Profile


@pytest.fixture(autouse=True)
def fresh_limits():
    ratelimit.reset()


def run(age, sex, meds, **more):
    result = engine.score(Profile(age, sex, meds=[m if isinstance(m, Med) else Med([m]) for m in meds], **more))
    return {h["id"]: h for h in result["harms"]}, result


def group(harm):
    return harm["status"] if harm["status"] != "ok" else harm["group"]


def test_names_file_has_no_scores():
    data = engine.names()
    assert set(data) == {"ingredients", "masks"} and len(data["ingredients"]) > 900
    assert all(set(item) == {"label", "terms"} for item in data["ingredients"].values())
    terms = [term for item in data["ingredients"].values() for term in item["terms"]]
    assert all(term == term.lower() and term.strip() for term in terms)
    for sheet in ("renal", "hypona", "bleed_base", "bleed_ddi", "fall", "cognition", "delirium", "kabs"):
        assert set(engine.tables()[sheet]) <= set(data["ingredients"]), sheet
    assert set(engine.tables()["fall_classes"]) <= set(engine.FALL_CLASS_LABEL)


def test_renal_adds_age_sex_and_egfr():
    harms, _ = run(86, "F", ["furosemide"])
    assert (harms["renal"]["model"], harms["renal"]["total"], group(harms["renal"])) == ("M1", 5, "mid")
    harms, _ = run(86, "F", ["furosemide"], egfr=25)
    assert (harms["renal"]["model"], harms["renal"]["total"], group(harms["renal"])) == ("M2", 7, "high")
    assert group(run(67, "M", ["furosemide"])[0]["renal"]) == "reference"
    assert group(run(86, "F", [Med(["furosemide"], "inj")])[0]["renal"]) == "reference"
    assert run(72, "F", ["naproxen", "naproxen", "furosemide"])[0]["renal"]["drug_score"] == 4


def test_hyponatremia_uses_history_only_when_known():
    assert [(h["model"], h["total"], group(h)) for h in (
        run(82, "M", ["furosemide"])[0]["hypona"],
        run(82, "M", ["furosemide"], hypona_history=False)[0]["hypona"],
        run(82, "M", ["furosemide"], hypona_history=True)[0]["hypona"],
    )] == [("M1", 4, "mid"), ("M2", 4, "mid"), ("M2", 9, "high")]
    assert group(run(70, "F", ["amlodipine"])[0]["hypona"]) == "reference"
    assert run(70, "F", ["losartan", "hydrochlorothiazide"])[0]["hypona"]["drug_score"] == 4
    assert run(70, "F", [Med(["losartan", "hydrochlorothiazide"])])[0]["hypona"]["drug_score"] == 2


def test_bleeding_needs_an_antithrombotic_and_counts_classes_once():
    assert group(run(78, "F", ["naproxen", "escitalopram"])[0]["bleed"]) == "not_applicable"
    harms, _ = run(78, "F", ["warfarin", "naproxen", "celecoxib", "escitalopram", "atorvastatin"])
    assert (harms["bleed"]["drug_score"], harms["bleed"]["total"], group(harms["bleed"])) == (6, 7, "high")
    assert [group(run(age, "F", ["aspirin"])[0]["bleed"]) for age in (66, 86)] == ["low", "mid"]
    assert run(70, "M", ["aspirin", "warfarin"])[0]["bleed"]["drug_score"] == 5


def test_falls_count_each_class_once():
    meds = ["zolpidem", "lorazepam", "alprazolam"]
    assert (run(76, "F", meds)[0]["fall"]["value"], group(run(76, "F", meds)[0]["fall"])) == (4, "mid")
    assert group(run(76, "F", ["amlodipine"])[0]["fall"]) == "reference"
    harms, _ = run(70, "M", [Med(["lidocaine"], "topical"), Med(["lorazepam"], "topical")])
    assert harms["fall"]["value"] == 2 and group(harms["cognition"]) == "reference"


def test_cognition_and_anticholinergic_burden():
    assert group(run(80, "F", ["amitriptyline"])[0]["cognition"]) == "mid"
    assert group(run(80, "F", ["amitriptyline", "lorazepam"])[0]["cognition"]) == "high"
    harm = run(70, "F", ["amitriptyline"])[0]["kabs"]
    assert (harm["status"], harm["group"], harm["value"]) == ("no_cutoff", None, 2)


def test_delirium_weights_by_daily_dose():
    harms, _ = run(82, "F", [Med(["amitriptyline"], "oral", 10)])
    assert (harms["delirium"]["value"], group(harms["delirium"])) == (1, "mid")
    assert run(82, "F", [Med(["lorazepam"], "oral", 4)])[0]["delirium"]["value"] == 1.6
    harms, _ = run(82, "F", ["lorazepam"])
    assert harms["delirium"]["value"] == 1 and any("가정" in note for note in harms["delirium"]["notes"])
    two = run(82, "F", [Med(["lorazepam"], "oral", 0.5), Med(["lorazepam"], "oral", 0.5)])[0]["delirium"]
    assert two["value"] == 1 and len(two["drugs"]) == 1


def test_interactions_and_reference_results():
    _, result = run(75, "M", ["warfarin", "naproxen", "celecoxib", "amlodipine"])
    assert [(d["score"], d["label"]) for d in result["ddi"]] == [(2, "병용 금기"), (1, "치료 변경 고려")]
    assert run(75, "M", ["warfarin"])[1]["ddi"] == []
    harms, result = run(70, "F", ["amlodipine"])
    assert all(set(h) == {"id", "title", "outcome", "kind", "status"} for h in harms.values())
    assert result["counts"] == {"ingredients": 1, "shown": 0, "high": 0}


def test_api_is_open_to_visitors():
    client = TestClient(app)
    book = client.get("/api/drs/ingredients").json()
    assert set(book["ingredients"][0]) == {"key", "label", "terms"}
    assert {"와파린", "warfarin"} <= {t for item in book["ingredients"] for t in item["terms"]}
    res = client.post("/api/drs/score", json={"age": 78, "sex": "F", "meds": [
        {"keys": ["warfarin"], "label": "와파린 2 mg"}, {"keys": ["naproxen"]}, {"keys": ["없는 성분"]}]})
    body = res.json()
    assert res.status_code == 200 and body["eligible"] and body["counts"]["ingredients"] == 2
    assert next(h for h in body["harms"] if h["id"] == "bleed")["total"] == 5
    assert client.post("/api/drs/score", json={"age": 60, "sex": "F", "meds": []}).json()["eligible"] is False


def test_api_rejects_malformed_requests_and_limits_visitors():
    client = TestClient(app)
    ok = {"age": 78, "sex": "F", "meds": [{"keys": ["warfarin"]}]}
    for wrong in (
        {"age": "78"}, {"age": 78.5}, {"age": 200}, {"sex": "X"}, {"egfr": -1}, {"egfr": float("nan")}, {"hypona_history": "yes"},
        {"meds": "warfarin"}, {"meds": [{"keys": []}]}, {"meds": [{"keys": ["a"], "route": "po"}]},
        {"meds": [{"keys": ["a"], "daily_mg": 0}]}, {"meds": [{"keys": ["a"]}] * 81},
    ):
        try:
            res = client.post("/api/drs/score", json={**ok, **wrong})
        except ValueError:
            continue
        assert res.status_code == 422, wrong
    ratelimit.reset()
    codes = [client.post("/api/drs/score", json=ok).status_code for _ in range(121)]
    assert codes[:120] == [200] * 120 and codes[120] == 429
