"""약물 위해 점수 계산"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from ... import params

NAMES = Path(__file__).parent / "data" / "ingredients.json"
MIN_AGE = 65
BANDS = ("65–69세", "70–74세", "75–79세", "80–84세", "85세 이상")
GROUP_LABEL = {"low": "저위험", "mid": "중위험", "high": "고위험"}
ROUTE_LABEL = {"oral": "경구", "inj": "주사", "topical": "외용"}

EGFR_BANDS = ((60, "eGFR 60 이상"), (30, "eGFR 30–59"), (15, "eGFR 15–29"), (0, "eGFR 15 미만"))
BLEED_GROUP_NAMES = ("NSAID", "SSRI", "SNRI", "단백분해효소 억제제")
DELIRIUM_BANDS = ("65–69세", "70–79세", "70–79세", "80–84세", "85세 이상")

FALL_CLASS_LABEL = {
    "AAD": "항부정맥제·디곡신", "AchEI": "콜린에스테라제 억제제", "AlphaB": "알파차단제", "AlphaB_S": "전립선 선택적 알파차단제",
    "Anes": "국소마취제", "Anti_Parkin": "항파킨슨제", "Antidep_OH": "기타 항우울제 (미르타자핀 등)",
    "Antidep_OL": "기타 항우울제 (부프로피온 등)", "Antiepileptics": "항뇌전증제", "Antihistamin_1": "1세대 항히스타민제",
    "Antipsychotics": "항정신병약", "BB": "베타차단제", "Benzodiazepine": "벤조디아제핀", "CCB": "칼슘통로차단제",
    "Clonidine": "클로니딘", "GI_Ach": "위장관 항콜린제", "GU_Ach": "비뇨기계 항콜린제", "Gabapentinoid": "가바펜티노이드",
    "Hypnotics": "기타 수면제", "Loop_D": "루프 이뇨제", "MuscleRX": "근이완제", "Opioids": "마약성 진통제", "RASI": "RAS 억제제",
    "SNRI": "SNRI", "SSRI": "SSRI", "TCA": "삼환계 항우울제", "Thiazide": "티아지드계 이뇨제", "Tramadol": "트라마돌",
    "Vasodilator": "혈관확장제", "Z-drug": "Z-약물 (졸피뎀 등)",
}


@lru_cache
def names() -> dict[str, Any]:
    return json.loads(NAMES.read_text(encoding="utf-8"))


def available() -> bool:
    return bool(params.drs())


def tables() -> dict[str, Any]:
    return params.drs()


def _r(name: str) -> Any:
    return tables()["rules"][name]


@lru_cache
def _ddi_index() -> dict[str, list[tuple[frozenset[str], frozenset[str], int, str, str]]]:
    index: dict[str, list] = {}
    for a, b, score, effect, criteria in tables()["ddi"]:
        pair = (frozenset(a), frozenset(b), score, effect, criteria)
        for key in {*a, *b}:
            index.setdefault(key, []).append(pair)
    return index


@dataclass
class Med:
    """약 목록의 한 줄"""

    keys: list[str]
    route: str = "oral"
    daily_mg: float | None = None
    label: str = ""


@dataclass
class Profile:
    age: int
    sex: str
    egfr: float | None = None
    hypona_history: bool | None = None
    meds: list[Med] = field(default_factory=list)


def _n(value: float) -> float | int:
    value = round(value, 2)
    return int(value) if value == int(value) else value


def _label(key: str) -> str:
    return names()["ingredients"].get(key, {}).get("label", key)


def _band(age: int) -> int:
    return min(max((age - 65) // 5, 0), 4)


def _systemic(profile: Profile, sheet: str = "") -> list[tuple[Med, list[str]]]:
    allowed = set(tables()["topical"].get(sheet, ()))
    out = []
    for med in profile.meds:
        keys = [k for k in med.keys if med.route != "topical" or k in allowed]
        if keys:
            out.append((med, keys))
    return out


def _unique_sum(profile: Profile, sheet: str) -> tuple[float, list[dict[str, Any]]]:
    table: dict[str, float] = tables()[sheet]
    combos = [(frozenset(names), score) for names, score in tables()["combos"].get(sheet, ())]
    seen: set[Any] = set()
    rows: list[dict[str, Any]] = []
    for _med, keys in _systemic(profile):
        rest = set(keys)
        for names, score in combos:
            if names <= rest:
                rest -= names
                if names not in seen:
                    seen.add(names)
                    if score:
                        rows.append({"name": " + ".join(_label(k) for k in sorted(names)), "score": _n(score), "note": "복합제"})
        for key in keys:
            if key in rest and key not in seen and table.get(key):
                seen.add(key)
                rows.append({"name": _label(key), "score": _n(table[key]), "note": ""})
    return sum(r["score"] for r in rows), rows


def _result(harm: dict[str, Any], status: str, **more: Any) -> dict[str, Any]:
    return {**harm, "status": status, **(more if status in ("ok", "no_cutoff") else {})}


def _renal(p: Profile) -> dict[str, Any]:
    harm = {"id": "renal", "title": "신기능 저하", "outcome": "90일 이내 eGFR 25% 이상 감소 또는 급성신손상", "kind": "sum"}
    table = tables()["renal"]
    combos = [frozenset(names) for names, _ in tables()["combos"].get("renal", ())]
    seen: set[tuple[str, str]] = set()
    rows = []
    for med in p.meds:
        skip: set[str] = set()
        for names in combos:
            if names <= set(med.keys):
                skip |= names
        for key in med.keys:
            score = table.get(key, {}).get(med.route, 0)
            if key in skip or not score or (key, med.route) in seen:
                continue
            seen.add((key, med.route))
            rows.append({"name": _label(key), "score": _n(score), "note": ROUTE_LABEL[med.route]})
    drug = sum(r["score"] for r in rows)
    if drug == 0:
        return _result(harm, "reference")
    model = "M2" if p.egfr is not None else "M1"
    band = _band(p.age)
    female = p.sex == "F"
    addons = [
        {"label": BANDS[band], "value": _r("renal_age")[model][band]},
        {"label": "여성" if female else "남성", "value": _r("renal_female") if female else 0},
    ]
    if p.egfr is not None:
        index = next(i for i, (cut, _) in enumerate(EGFR_BANDS) if p.egfr >= cut)
        addons.append({"label": EGFR_BANDS[index][1], "value": _r("renal_egfr")[index]})
    total = round(drug + sum(a["value"] for a in addons), 2)
    low, mid, high = _r("renal_cuts")[model]
    group = "high" if total > high else "mid" if total > mid else "low" if total > low else None
    if group is None:
        return _result(harm, "reference")
    return _result(
        harm, "ok", group=group, group_label=GROUP_LABEL[group], model=model, drug_score=_n(drug), total=_n(total), value=_n(total),
        addons=addons, drugs=rows, scale={"low": low, "mid": mid, "high": high, "over": True},
        basis=f"총점 {model} 기준: {low} 초과 저위험, {mid} 초과 중위험, {high} 초과 고위험",
        notes=[] if p.egfr is not None else ["eGFR을 넣으면 eGFR 가산점을 더한 기준(M2)으로 계산"],
    )


def _hypona(p: Profile) -> dict[str, Any]:
    harm = {"id": "hypona", "title": "저나트륨혈증", "outcome": "90일 이내 혈청 Na 130 mmol/L 미만", "kind": "sum"}
    drug, rows = _unique_sum(p, "hypona")
    if drug == 0:
        return _result(harm, "reference")
    model = "M2" if p.hypona_history is not None else "M1"
    addons = [
        {"label": "80세 이상" if p.age >= 80 else "65–79세", "value": _r("hypona_age80")[model] if p.age >= 80 else 0},
        {"label": "남성" if p.sex == "M" else "여성", "value": _r("hypona_male")[model] if p.sex == "M" else 0},
    ]
    if p.hypona_history is not None:
        if p.hypona_history:
            addons.append({"label": "저나트륨혈증 과거력 있음", "value": _r("hypona_history")})
        else:
            addons.append({"label": "저나트륨혈증 과거력 없음", "value": 0})
    total = drug + sum(a["value"] for a in addons)
    low, mid, high = _r("hypona_starts")[model]
    group = "high" if total >= high else "mid" if total >= mid else "low" if total >= low else None
    if group is None:
        return _result(harm, "reference")
    return _result(
        harm, "ok", group=group, group_label=GROUP_LABEL[group], model=model, drug_score=_n(drug), total=_n(total), value=_n(total),
        addons=addons, drugs=rows, scale={"low": low, "mid": mid, "high": high, "over": False},
        basis=f"총점 {model} 기준: {low}점 이상 저위험, {mid}점 이상 중위험, {high}점 이상 고위험",
        notes=[] if model == "M2" else ["입원 전 6개월 내 저나트륨혈증 과거력을 넣으면 과거력을 반영한 기준(M2)으로 계산"],
    )


def _bleed(p: Profile) -> dict[str, Any]:
    harm = {"id": "bleed", "title": "출혈", "outcome": "90일 이내 응급실 방문·입원 시 출혈", "kind": "sum"}
    base_table, ddi_table = tables()["bleed_base"], tables()["bleed_ddi"]
    base: dict[str, float] = {}
    for _med, keys in _systemic(p):
        for key in keys:
            if key in base_table:
                base[key] = base_table[key]
    if not base:
        return _result(harm, "not_applicable")
    units: dict[str, list[str]] = {}
    for _med, keys in _systemic(p, "bleed_ddi"):
        found = [k for k in keys if k in ddi_table and k not in base]
        if not found:
            continue
        group = next((ddi_table[k] for k in found if ddi_table[k] and not ddi_table[k].startswith("묶음:")), "")
        unit = group or "+".join(sorted(found))
        units.setdefault(unit, [])
        units[unit] += [_label(k) for k in found if _label(k) not in units[unit]]
    rows = [{"name": _label(k), "score": _n(v), "note": "항혈전제"} for k, v in base.items()]
    for unit, names in units.items():
        note = f"병용 ({unit})" if unit in BLEED_GROUP_NAMES else "병용"
        rows.append({"name": ", ".join(names), "score": 1, "note": note})
    band = _band(p.age)
    male = p.sex == "M"
    addons = [
        {"label": BANDS[band], "value": _r("bleed_age")[band]},
        {"label": "남성" if male else "여성", "value": _r("bleed_male") if male else 0},
    ]
    drug = sum(base.values()) + len(units)
    total = drug + sum(a["value"] for a in addons)
    low, mid, high = _r("bleed_starts")
    group = "high" if total >= high else "mid" if total >= mid else "low"
    return _result(
        harm, "ok", group=group, group_label=GROUP_LABEL[group], model="", drug_score=_n(drug), total=_n(total), value=_n(total),
        addons=addons, drugs=rows, scale={"low": low, "mid": mid, "high": high, "over": False},
        basis=f"총점 기준: {low}–{mid - 1}점 저위험, {mid}–{high - 1}점 중위험, {high}점 이상 고위험", notes=[],
    )


def _fall(p: Profile) -> dict[str, Any]:
    harm = {"id": "fall", "title": "낙상", "outcome": "90일 이내 낙상 관련 골절", "kind": "age"}
    table, class_score = tables()["fall"], tables()["fall_classes"]
    classes: dict[str, list[str]] = {}
    for _med, keys in _systemic(p, "fall"):
        for key in keys:
            if key in table:
                members = classes.setdefault(table[key], [])
                if _label(key) not in members:
                    members.append(_label(key))
    drug = sum(class_score[c] for c in classes)
    low = _r("fall_low")
    if drug < low:
        return _result(harm, "reference")
    band = _band(p.age)
    mid, high = _r("fall_mid")[band], _r("fall_high")[band]
    group = "high" if drug >= high else "mid" if drug >= mid else "low"
    rows = [{"name": FALL_CLASS_LABEL.get(c, c), "score": _n(class_score[c]), "note": ", ".join(members)} for c, members in classes.items()]
    return _result(
        harm, "ok", group=group, group_label=GROUP_LABEL[group], model="", drug_score=_n(drug), total=_n(drug), value=_n(drug),
        addons=[], drugs=rows, scale={"low": low, "mid": mid, "high": high, "over": False},
        basis=f"{BANDS[band]} 기준: {low}점 이상 저위험, {_n(mid)}점 이상 중위험, {_n(high)}점 이상 고위험",
        notes=["같은 계열의 약은 한 번만 합산"],
    )


def _cognition(p: Profile) -> dict[str, Any]:
    harm = {"id": "cognition", "title": "인지기능 저하", "outcome": "6–18개월 이내 치매 진단, 치매 약제 처방, MMSE 26점 이하 등", "kind": "age"}
    drug, rows = _unique_sum(p, "cognition")
    if drug == 0:
        return _result(harm, "reference")
    band = _band(p.age)
    mid, high = _r("cognition_mid")[p.sex][band], _r("cognition_high")[p.sex][band]
    group = "high" if drug >= high else "mid" if drug >= mid else "low"
    who = f"{BANDS[band]} {'남성' if p.sex == 'M' else '여성'}"
    return _result(
        harm, "ok", group=group, group_label=GROUP_LABEL[group], model="", drug_score=_n(drug), total=_n(drug), value=_n(drug),
        addons=[], drugs=rows, scale={"low": 1, "mid": mid, "high": high, "over": False},
        basis=f"{who} 기준: 1점 이상 저위험, {mid}점 이상 중위험, {high}점 이상 고위험", notes=[],
    )


def _delirium(p: Profile) -> dict[str, Any]:
    harm = {"id": "delirium", "title": "섬망", "outcome": "90일 이내 섬망 처치 약제 사용, 섬망 관련 주호소 등", "kind": "age"}
    table = tables()["delirium"]
    doses: dict[tuple[str, bool], list[float | None]] = {}
    for med, keys in _systemic(p):
        for key in keys:
            if key in table:
                dose = med.daily_mg if len(med.keys) == 1 and med.daily_mg and med.daily_mg > 0 else None
                doses.setdefault((key, med.route == "inj"), []).append(dose)
    rows = []
    assumed = False
    for (key, injected), given in doses.items():
        entry = table[key]
        standard = entry.get("dose_inj" if injected else "dose") or entry.get("dose")
        known = [d for d in given if d is not None]
        if known and len(known) == len(given) and standard:
            daily = sum(known)
            weight = daily / (daily + standard)
            note = f"1일 {_n(daily)} mg ÷ ({_n(daily)} + 기준 {_n(standard)} mg)"
        else:
            weight, assumed = 0.5, True
            note = "용량 모름: 노인 기준 용량으로 가정 (× 0.5)"
        rows.append({"name": _label(key), "score": round(entry["score"] * weight, 2), "note": note})
    drug = round(sum(r["score"] for r in rows), 2)
    if drug <= 0:
        return _result(harm, "reference")
    notes = ["약점수 × 1일 처방량 ÷ (1일 처방량 + 노인 기준 1일 용량)"]
    if assumed:
        notes.append("1일 용량을 넣지 않은 약은 노인 기준 용량으로 가정")
    band = _band(p.age)
    mid, high = _r("delirium_mid")[band], _r("delirium_high")[band]
    group = "high" if drug >= high else "mid" if drug >= mid else "low"
    return _result(
        harm, "ok", group=group, group_label=GROUP_LABEL[group], model="", drug_score=_n(drug), total=_n(drug), value=_n(drug),
        addons=[], drugs=rows, scale={"low": 0, "mid": mid, "high": high, "over": False},
        basis=f"{DELIRIUM_BANDS[band]} 기준: 0점 초과 저위험, {_n(mid)}점 이상 중위험, {_n(high)}점 이상 고위험",
        notes=notes,
    )


def _kabs(p: Profile) -> dict[str, Any]:
    harm = {"id": "kabs", "title": "항콜린부작용", "outcome": "한국형 항콜린부담점수 (KABS)", "kind": "age"}
    drug, rows = _unique_sum(p, "kabs")
    if drug == 0:
        return _result(harm, "reference")
    return _result(
        harm, "no_cutoff", group=None, group_label="", model="", drug_score=_n(drug), total=_n(drug), value=_n(drug),
        addons=[], drugs=rows, scale=None, basis="위험군 기준 확정 전 (점수만 표시)", notes=[],
    )


def _ddi(p: Profile) -> list[dict[str, Any]]:
    have: set[str] = set()
    for med in p.meds:
        if med.route != "topical":
            have |= set(med.keys)
    index = _ddi_index()
    found: dict[tuple, dict[str, Any]] = {}
    for key in have:
        for a, b, score, effect, criteria in index.get(key, ()):
            if a <= have and b <= have and (a, b) not in found:
                found[(a, b)] = {
                    "a": " + ".join(_label(k) for k in sorted(a)), "b": " + ".join(_label(k) for k in sorted(b)),
                    "score": score, "label": "병용 금기" if score == 2 else "치료 변경 고려", "effect": effect, "criteria": criteria,
                }
    return sorted(found.values(), key=lambda r: (-r["score"], r["a"], r["b"]))


def score(profile: Profile) -> dict[str, Any]:
    known = names()["ingredients"]
    meds = [Med([k for k in dict.fromkeys(m.keys) if k in known], m.route, m.daily_mg, m.label) for m in profile.meds]
    p = Profile(profile.age, profile.sex, profile.egfr, profile.hypona_history, [m for m in meds if m.keys])
    harms = [f(p) for f in (_renal, _hypona, _bleed, _fall, _cognition, _delirium, _kabs)]
    return {
        "age_band": BANDS[_band(p.age)],
        "harms": harms,
        "ddi": _ddi(p),
        "counts": {
            "ingredients": len({k for m in p.meds for k in m.keys}),
            "shown": sum(h["status"] in ("ok", "no_cutoff") for h in harms),
            "high": sum(h.get("group") == "high" for h in harms),
        },
    }
