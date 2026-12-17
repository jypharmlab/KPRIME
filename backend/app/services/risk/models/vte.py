"""정맥혈전색전증(VTE) 환자의 재발·출혈 동적 예측모델 (전체 버전)"""
from ..core import Patient, Result, RiskModel, sigmoid

_PDC_LABEL = {"mid": "복약순응도 0.8–0.9", "low": "복약순응도 0.8 미만"}


class _VteBase(RiskModel):
    output = "probability"
    population = "경구 항응고제로 치료 중인 VTE 환자 (활동성 암 제외)"
    method = "LASSO 로지스틱 회귀 (시간 의존 변수 포함)"
    citation = "Jeong J, Ah YM, Han JM, Min S, Shin J, Heo KN, Lee JY. J Thromb Haemost. 2026;24:1747–1758."
    doi = "10.1016/j.jtha.2026.01.018"
    requires = ("vte", "oral_anticoagulant")
    requires_text = "정맥혈전색전증으로 경구 항응고제 복용 중"
    min_age = 20
    required = ("vte_type", "oac_type", "oac_duration_months", "oac_pdc")
    calibration: tuple[float, float] | None = None
    unavailable_reason = (
        "논문의 식은 보정 전 값을 내고, 논문은 이를 Platt 보정한 값을 확률로 제시합니다. "
        "보정 계수가 논문에 수치로 없어 연구실 자료가 필요합니다."
    )
    caveats = (
        "동반질환은 최근 6개월, 병용 약물은 예측 시점 기준입니다.",
        "논문에 고위험 기준값이 수치로 제시되지 않아 위험군 분류 없이 예측 확률만 표시합니다.",
        "논문은 임상에 적용하기 전에 재보정과 외부 검증이 반드시 필요하다고 밝히고 있습니다.",
    )

    @property
    def available(self) -> bool:
        return self.calibration is not None and bool(self.k)

    def exclusions(self, p: Patient) -> list[str]:
        if p.get("cancer"):
            return ["활동성 암 환자는 모델 개발 대상에서 제외됨"]
        return []

    def terms(self, p: Patient, t: float, age5: int) -> list[tuple[str, float]]:
        raise NotImplementedError

    def eta(self, p: Patient, r: Result | None = None) -> float:
        t = min(p["oac_duration_months"] / 12.0, 2.0)
        age5 = p["age"] // 5
        eta = self.k["intercept"]
        for label, value in self.terms(p, t, age5):
            eta += value
            if r is not None:
                r.add(label, round(value, 4))
        pdc = p["oac_pdc"]
        if pdc in self.k["pdc"]:
            eta += self.k["pdc"][pdc]
            if r is not None:
                r.add(_PDC_LABEL[pdc], self.k["pdc"][pdc])
        return eta

    def compute(self, p: Patient, r: Result) -> None:
        months = p["oac_duration_months"]
        if months > 24:
            r.notes.append("치료 기간이 모델 개발 범위(2년)를 넘어 2년으로 계산했습니다.")
        elif months < 3:
            r.notes.append("치료 3개월 미만은 모델 개발 범위 밖입니다 (논문의 첫 예측 시점은 90일).")
        slope, intercept = self.calibration
        r.probability = sigmoid(slope * self.eta(p, r) + intercept)


def _on(p: Patient, key: str, coef: float) -> float:
    return coef if p.get(key) else 0.0


class VteRecurrenceOnTreatment(_VteBase):
    id = "vte_recur_on"
    title = "항응고 치료 중 VTE 재발"
    outcome = "VTE 재발"
    horizon = "90일"
    performance = "AUROC 0.715 (낙관도 보정)"
    fields = (
        "age", "sex", "vte_type", "oac_type", "oac_duration_months", "oac_pdc", "immobilization",
        "renal_disease", "heart_failure", "copd", "sepsis", "af",
        "megestrol", "gabapentinoid", "antibiotic", "statin", "cancer",
    )

    def terms(self, p, t, age5):
        c = self.k["coef"]
        return [
            ("치료 기간", c["time"] * t),
            ("폐색전증", c["pe"] if p["vte_type"] == "pe" else 0.0),
            ("나이", c["age"] * age5),
            ("에독사반 × 치료 기간", c["edoxaban_time"] * t if p["oac_type"] == "edoxaban" else 0.0),
            ("7일 이상 입원", _on(p, "immobilization", c["immobilization"])),
            ("만성 신질환 × 치료 기간²", _on(p, "renal_disease", c["renal_time2"] * t * t)),
            ("심부전", _on(p, "heart_failure", c["heart_failure"])),
            ("만성 폐쇄성 폐질환", _on(p, "copd", c["copd"])),
            ("패혈증", _on(p, "sepsis", c["sepsis"])),
            ("심방세동 × 치료 기간", _on(p, "af", c["af_time"] * t)),
            ("메게스트롤", _on(p, "megestrol", c["megestrol"])),
            ("가바펜티노이드", _on(p, "gabapentinoid", c["gabapentinoid"])),
            ("전신 항생제", _on(p, "antibiotic", c["antibiotic"])),
            ("스타틴", _on(p, "statin", c["statin"])),
        ]


class VteMajorBleeding(_VteBase):
    id = "vte_bleed_on"
    title = "항응고 치료 중 주요 출혈"
    outcome = "주요 출혈"
    horizon = "90일"
    performance = "AUROC 0.828 (낙관도 보정)"
    fields = (
        "age", "sex", "vte_type", "oac_type", "oac_duration_months", "oac_pdc",
        "hypertension", "ischemic_stroke", "dementia", "anemia", "bleed_gi", "bleed_other", "cancer",
    )

    def terms(self, p, t, age5):
        c = self.k["coef"]
        bleeding = p.get("bleed_gi") or p.get("bleed_other")
        return [
            ("폐색전증", c["pe"] if p["vte_type"] == "pe" else 0.0),
            ("여성", c["female"] if p["sex"] == "F" else 0.0),
            ("나이", c["age"] * age5),
            ("고혈압", _on(p, "hypertension", c["hypertension"])),
            ("허혈성 뇌졸중", _on(p, "ischemic_stroke", c["ischemic_stroke"])),
            ("치매", _on(p, "dementia", c["dementia"])),
            ("빈혈", _on(p, "anemia", c["anemia"])),
            ("출혈 병력 (치료 기간에 따라 증가)", (c["bleeding"] + c["bleeding_time"] * t + c["bleeding_time2"] * t * t) if bleeding else 0.0),
        ]


class VteRecurrenceOffTreatment(_VteBase):
    id = "vte_recur_off"
    title = "항응고제 중단 후 VTE 재발"
    outcome = "지금 항응고제를 중단할 경우의 VTE 재발"
    horizon = "중단 후 90일"
    performance = "AUROC 0.679 (낙관도 보정)"
    fields = (
        "age", "sex", "vte_type", "oac_type", "oac_duration_months", "oac_pdc", "vte_recurrence_90d",
        "ischemic_stroke", "heart_failure", "paralysis", "diabetes",
        "hormonal_chemo", "antibiotic", "cancer",
    )

    def terms(self, p, t, age5):
        c = self.k["coef"]
        return [
            ("총 치료 기간", c["time"] * t),
            ("폐색전증", c["pe"] if p["vte_type"] == "pe" else 0.0),
            ("나이", c["age"] * age5),
            ("허혈성 뇌졸중", _on(p, "ischemic_stroke", c["ischemic_stroke"])),
            ("심부전", _on(p, "heart_failure", c["heart_failure"])),
            ("마비", _on(p, "paralysis", c["paralysis"])),
            ("당뇨병", _on(p, "diabetes", c["diabetes"])),
            ("호르몬 항암요법", _on(p, "hormonal_chemo", c["hormonal_chemo"])),
            ("전신 항생제", _on(p, "antibiotic", c["antibiotic"])),
            ("최근 90일 내 VTE 재발", _on(p, "vte_recurrence_90d", c["vte_recurrence_90d"])),
        ]
