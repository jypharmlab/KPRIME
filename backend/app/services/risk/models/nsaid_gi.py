"""고령 NSAID 사용자의 중증 위장관 합병증 위험 점수"""
from ..core import Patient, Result, RiskModel


class NsaidGiComplication(RiskModel):
    id = "nsaid_gi"
    title = "NSAID 관련 중증 위장관 합병증"
    outcome = "위장관 출혈·천공으로 인한 입원 또는 응급실 방문"
    horizon = "NSAID 사용 기간 중"
    population = "NSAID를 30일 넘게 사용하는 65세 이상 환자"
    method = "LASSO 로지스틱 회귀 기반 점수"
    performance = "AUROC 0.79 (외부 검증)"
    citation = "Lee S, Heo KN, Lee MY, Ah YM, Shin J, Lee JY. Br J Clin Pharmacol. 2023;89(7)."
    doi = "10.1111/bcp.15696"
    requires = ("nsaid", "nsaid_long")
    requires_text = "NSAID를 30일 넘게 사용 중"
    min_age = 65
    fields = (
        "age", "sex", "nsaid", "nsaid_long", "nsaid_type", "nsaid_high_dose", "ppi", "h2ra",
        "oral_anticoagulant", "antiplatelet", "glucocorticoid", "ssri", "lmwh", "bisphosphonate",
        "bleed_gi", "renal_severe", "cirrhosis", "cancer",
    )
    required = ("nsaid_type",)
    caveats = (
        "환자-대조군 연구로 개발되어 절대 발생 확률은 제시하지 않고 점수와 위험군만 표시합니다.",
        "식도정맥류, 위장관암, 말로리-바이스 증후군 환자는 모델 개발 대상에서 제외되었습니다.",
        "동반질환은 NSAID 시작 전 6개월 기준입니다. 병용 약물은 최근 30일 처방 중 NSAID 사용 기간의 80% 이상 "
        "함께 사용한 경우입니다. '암'은 위장관암을 제외한 암입니다.",
        "본문 Table 2의 점수표를 따릅니다. 보충자료의 계산 예시(Table S3)는 일부 점수가 달라 "
        "기준값 근처에서 1점 차이가 날 수 있습니다.",
    )

    def compute(self, p: Patient, r: Result) -> None:
        k = self.k["points"]
        age = p["age"]
        if age >= 85:
            r.add("85세 이상", k["age_85"])
        elif age >= 75:
            r.add("75–84세", k["age_75"])
        if p["sex"] == "M":
            r.add("남성", k["male"])
        if p.get("nsaid_high_dose"):
            r.add("고용량 NSAID", k["high_dose"])
        if p["nsaid_type"] == "nonselective":
            r.add("비선택적 NSAID", k["nonselective"])
        if p.get("ppi"):
            r.add("PPI 병용", k["ppi"])
        if p.get("h2ra"):
            r.add("H2 수용체 길항제 병용", k["h2ra"])

        anticoagulant = bool(p.get("oral_anticoagulant"))
        antiplatelet = p.get("antiplatelet", "none")
        if anticoagulant and antiplatelet == "dual":
            r.add("경구 항응고제 + 항혈소판제 2종", k["oac_dual"])
        elif antiplatelet == "dual":
            r.add("항혈소판제 2종", k["antiplatelet_dual"])
        elif anticoagulant:
            r.add("경구 항응고제", k["oac"])
            if antiplatelet == "single":
                r.notes.append(
                    "경구 항응고제와 항혈소판제 1종 병용은 논문에 해당 범주가 없어 "
                    "'항응고제 단독'으로 계산했습니다."
                )
        elif antiplatelet == "single":
            r.add("항혈소판제 1종", k["antiplatelet_single"])

        for key, label in (
            ("glucocorticoid", "글루코코르티코이드 병용"),
            ("ssri", "SSRI 병용"),
            ("lmwh", "저분자량 헤파린 병용"),
            ("bisphosphonate", "비스포스포네이트 병용"),
            ("bleed_gi", "위장관 출혈·천공 병력"),
            ("renal_severe", "중증 신질환"),
            ("cirrhosis", "간경변"),
            ("cancer", "암"),
        ):
            if p.get(key):
                r.add(label, k[key])

        r.score = sum(f.value for f in r.factors)
        self.apply_bands(r)
