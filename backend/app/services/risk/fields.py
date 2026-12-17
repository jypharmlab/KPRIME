"""환자 입력 항목 목록"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Field:
    id: str
    label: str
    section: str
    type: str = "bool"
    help: str = ""
    options: tuple[tuple[str, str], ...] = ()
    min: float | None = None
    max: float | None = None
    unit: str = ""
    group: str = ""
    parent: str = ""


# 화면에 보이는 순서
SECTIONS: tuple[tuple[str, str, str], ...] = (
    ("basic", "기본 정보", ""),
    ("history", "진단·병력", "해당 항목만 선택 (미선택은 ‘없음’으로 계산)"),
    ("medication", "현재 사용 약물", "최근 1개월 이내 사용 약물"),
)

_F = Field

FIELD_LIST: tuple[Field, ...] = (
    # 기본 정보
    _F("age", "나이", "basic", "int", min=18, max=120, unit="세"),
    _F("sex", "성별", "basic", "enum", options=(("M", "남성"), ("F", "여성"))),
    # 진단·병력
    _F("hx_aki", "급성 신손상 병력", "history", group="신장",
       help="최근 6개월 이내. 3개월 이내는 옆 항목 선택"),
    _F("aki_recent", "최근 3개월 이내 급성 신손상", "history", group="신장",
       help="급성 신손상 모델 제외 대상"),
    _F("renal_disease", "만성 신질환", "history", group="신장"),
    _F("renal_severe", "중증 신질환", "history", group="신장",
       help="만성 신질환에 포함"),
    _F("dialysis_esrd", "투석 중 또는 말기 신부전", "history", group="신장",
       help="급성 신손상 모델 제외 대상, 중증 신질환에 포함"),
    _F("af", "심방세동", "history", group="심혈관"),
    _F("vte", "정맥혈전색전증", "history", group="심혈관",
       help="심부정맥혈전증(DVT) 또는 폐색전증(PE)"),
    _F("hypertension", "고혈압", "history", group="심혈관"),
    _F("heart_failure", "심부전", "history", group="심혈관"),
    _F("cerebrovascular", "뇌혈관질환", "history", group="뇌·신경"),
    _F("ischemic_stroke", "허혈성 뇌졸중·일과성 허혈발작", "history", group="뇌·신경",
       help="뇌혈관질환에 포함"),
    _F("dementia", "치매", "history", group="뇌·신경"),
    _F("paralysis", "마비", "history", group="뇌·신경", help="편마비·하지마비 등"),
    _F("uti", "요로감염", "history", group="감염"),
    _F("sepsis", "패혈증", "history", group="감염"),
    _F("bleed_gi", "위장관 출혈·천공 병력", "history", group="출혈"),
    _F("bleed_other", "그 외 부위 출혈 병력", "history", group="출혈", help="두개내 출혈 등"),
    _F("copd", "만성 폐쇄성 폐질환", "history", group="그 외"),
    _F("diabetes", "당뇨병", "history", group="그 외"),
    _F("anemia", "빈혈", "history", group="그 외"),
    _F("cirrhosis", "간경변", "history", group="그 외"),
    _F("cancer", "암", "history", group="그 외", help="최근 6개월 이내 진단 또는 치료"),
    # 현재 사용 약물
    _F("beta_blocker", "베타차단제", "medication", group="심혈관계"),
    _F("raasi", "RAAS 억제제", "medication", group="심혈관계", help="ACE 억제제·ARB 등"),
    _F("diuretic_loop", "루프 이뇨제", "medication", group="심혈관계"),
    _F("diuretic_thiazide", "티아지드계 이뇨제", "medication", group="심혈관계",
       help="티아지드 유사 이뇨제 포함"),
    _F("diuretic_k_sparing", "칼륨보존 이뇨제", "medication", group="심혈관계"),
    _F("statin", "스타틴", "medication", group="심혈관계"),
    _F("oral_anticoagulant", "경구 항응고제", "medication", group="항혈전제", help="와파린·DOAC"),
    _F("lmwh", "저분자량 헤파린", "medication", group="항혈전제"),
    _F("antiplatelet", "항혈소판제", "medication", "enum", group="항혈전제",
       options=(("none", "사용 안 함"), ("single", "1종"), ("dual", "2종 병용"))),
    _F("ppi", "프로톤펌프억제제(PPI)", "medication", group="소화기계"),
    _F("h2ra", "H2 수용체 길항제", "medication", group="소화기계"),
    _F("laxative", "완하제", "medication", group="소화기계"),
    _F("nsaid", "NSAID", "medication", group="진통·소염·신경계"),
    _F("opioid_regular", "마약성 진통제", "medication", group="진통·소염·신경계", help="정기 복용하는 경우"),
    _F("glucocorticoid", "전신 글루코코르티코이드", "medication", group="진통·소염·신경계"),
    _F("gabapentinoid", "가바펜티노이드", "medication", group="진통·소염·신경계", help="가바펜틴·프레가발린"),
    _F("ssri", "SSRI", "medication", group="진통·소염·신경계"),
    _F("aminoglycoside", "아미노글리코사이드계 항생제", "medication", group="항감염제",
       help="전신 항생제에 포함"),
    _F("antibiotic", "전신 항생제", "medication", group="항감염제"),
    _F("antineoplastic", "항암제", "medication", group="항암제", help="세포독성·표적·호르몬 항암제"),
    _F("hormonal_chemo", "호르몬 항암요법", "medication", group="항암제",
       help="타목시펜, GnRH 유사체, 아로마타제 억제제, 항안드로겐제 등"),
    _F("megestrol", "메게스트롤", "medication", group="그 외"),
    _F("bisphosphonate", "비스포스포네이트", "medication", group="그 외"),
    _F("contrast_iodinated", "요오드 조영제", "medication", "enum", group="그 외",
       options=(("none", "사용 안 함"), ("low", "저삼투성"), ("high", "고삼투성"))),
    _F("vte_type", "VTE 유형", "history", "enum", parent="vte",
       options=(("dvt", "심부정맥혈전증"), ("pe", "폐색전증"))),
    _F("vte_recurrence_90d", "최근 90일 이내 VTE 재발", "history", parent="vte"),
    _F("immobilization", "7일 이상 입원 중", "history", parent="vte"),
    _F("oac_type", "항응고제 종류", "medication", "enum", parent="oral_anticoagulant",
       options=(("apixaban", "아픽사반"), ("dabigatran", "다비가트란"), ("edoxaban", "에독사반"),
                ("rivaroxaban", "리바록사반"), ("warfarin", "와파린"))),
    _F("oac_duration_months", "항응고제 치료 기간", "medication", "number", parent="oral_anticoagulant",
       min=0, max=600, unit="개월"),
    _F("oac_pdc", "최근 90일 복약순응도(PDC)", "medication", "enum", parent="oral_anticoagulant",
       options=(("good", "0.9 이상"), ("mid", "0.8–0.9"), ("low", "0.8 미만"))),
    _F("nsaid_long", "NSAID를 30일 넘게 사용 중", "medication", parent="nsaid",
       help="해당 시 NSAID 위장관 합병증 모델 적용"),
    _F("nsaid_type", "NSAID 종류", "medication", "enum", parent="nsaid",
       options=(("nonselective", "비선택적"), ("cox2", "COX-2 선택적"))),
    _F("nsaid_high_dose", "고용량 NSAID", "medication", parent="nsaid",
       help="1일 권장용량(WHO DDD) 초과 또는 NSAID 2종 이상 병용"),
    _F("lung_cancer", "폐암", "medication", parent="antineoplastic", group="암·항암요법"),
    _F("antineoplastic_initiation", "항암치료를 새로 시작", "medication", parent="antineoplastic",
       group="암·항암요법"),
    _F("antineoplastic_cytotoxic", "세포독성 항암제 포함 요법", "medication", parent="antineoplastic",
       group="암·항암요법"),
    _F("chemo_ddi", "항암제 관련 유의한 약물상호작용", "medication", parent="antineoplastic",
       group="암·항암요법", help="Lexicomp D·X 등급 또는 Micromedex major·contraindicated"),
    _F("cci_gt6", "Charlson 동반질환지수 6점 초과", "medication", parent="antineoplastic", group="환자 상태"),
    _F("ed_visit_3m", "최근 3개월 이내 응급실 방문", "medication", parent="antineoplastic", group="환자 상태"),
    _F("n_cns_drugs", "중추신경계 작용 약물 수", "medication", "int", parent="antineoplastic",
       group="약물 수", min=0, max=30, unit="개",
       help="항전간제, 항정신병약, 벤조디아제핀, Z-drug, TCA, SSRI, SNRI, 마약성 진통제"),
    _F("n_medications", "복용 중인 약물 수", "medication", "int", parent="antineoplastic",
       group="약물 수", min=0, max=60, unit="개"),
)

FIELDS: dict[str, Field] = {f.id: f for f in FIELD_LIST}

IMPLICATIONS: tuple[tuple[str, str], ...] = (
    ("antineoplastic", "cancer"),
    ("lung_cancer", "cancer"),
    ("ischemic_stroke", "cerebrovascular"),
    ("aminoglycoside", "antibiotic"),
    ("dialysis_esrd", "renal_severe"),
    ("renal_severe", "renal_disease"),
)


def clean(raw: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    patient: dict[str, Any] = {}
    errors: list[str] = []
    for key, value in raw.items():
        f = FIELDS.get(key)
        if f is None or value is None or value == "":
            continue
        if f.type == "bool":
            if not isinstance(value, bool):
                errors.append(f"{f.label}: 예/아니오 값이어야 합니다.")
                continue
            patient[key] = value
        elif f.type == "enum":
            if not isinstance(value, str) or value not in {v for v, _ in f.options}:
                errors.append(f"{f.label}: 선택할 수 없는 값입니다.")
                continue
            patient[key] = value
        else:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                errors.append(f"{f.label}: 숫자여야 합니다.")
                continue
            low = -math.inf if f.min is None else f.min
            high = math.inf if f.max is None else f.max
            if not (low <= value <= high) or (isinstance(value, float) and math.isinf(value)):
                errors.append(f"{f.label}: {low:g}–{high:g}{f.unit} 범위로 입력하세요.")
                continue
            if f.type == "int" and value != int(value):
                errors.append(f"{f.label}: 정수여야 합니다.")
                continue
            patient[key] = int(value) if f.type == "int" else float(value)
    return patient, errors


def derive(patient: dict[str, Any]) -> dict[str, Any]:
    p = dict(patient)
    for _ in range(2):
        for src, dst in IMPLICATIONS:
            if p.get(src):
                p[dst] = True
    return p
