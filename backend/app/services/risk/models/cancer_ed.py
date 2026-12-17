"""항암치료 중인 고령 환자의 응급실 방문 위험 점수"""
from ..core import Patient, Result, RiskModel


class CancerEdVisit(RiskModel):
    id = "cancer_ed"
    title = "항암치료 중 응급실 방문"
    outcome = "응급실 방문"
    horizon = "30일"
    population = "항암제 치료를 받는 65세 이상 환자"
    method = "LASSO 회귀 기반 점수 (12개 변수)"
    performance = "C-statistic 0.76 (외부 검증)"
    citation = "Suh Y, Jeong J, Park SM, Heo KN, Lee MY, Ah YM, et al. Sci Rep. 2024;14:1485."
    doi = "10.1038/s41598-024-51981-0"
    requires = ("antineoplastic",)
    requires_text = "항암제 치료 중"
    min_age = 65
    fields = (
        "age", "sex", "antineoplastic", "ed_visit_3m", "lung_cancer", "af", "bleed_gi", "bleed_other", "cci_gt6",
        "antineoplastic_initiation", "antineoplastic_cytotoxic", "chemo_ddi",
        "n_cns_drugs", "opioid_regular", "laxative", "megestrol", "n_medications",
    )
    required = ("n_cns_drugs", "n_medications")
    caveats = (
        "약물은 기준일 직전 1주 중 3일을 초과해 사용한 경우를 기준으로 합니다.",
        "논문의 '주요 출혈' 정의(보충자료 Table S4)를 확인하지 못해, 이 도구에서는 출혈 병력 항목 중 하나라도 있으면 해당하는 것으로 계산합니다.",
    )

    def compute(self, p: Patient, r: Result) -> None:
        k = self.k["points"]
        checks = (
            (p.get("ed_visit_3m"), "최근 3개월 내 응급실 방문", "ed_visit_3m"),
            (p.get("lung_cancer"), "폐암", "lung_cancer"),
            (p.get("af"), "심방세동", "af"),
            (p.get("bleed_gi") or p.get("bleed_other"), "주요 출혈 병력", "bleeding"),
            (p.get("cci_gt6"), "Charlson 동반질환지수 6점 초과", "cci_gt6"),
            (p.get("antineoplastic_initiation"), "항암치료 신규 시작", "initiation"),
            (p.get("antineoplastic_cytotoxic"), "세포독성 항암제 포함 요법", "cytotoxic"),
            (p.get("chemo_ddi"), "항암제 관련 약물상호작용", "chemo_ddi"),
            (p["n_cns_drugs"] >= 3, "중추신경계 작용 약물 3개 이상", "cns_3"),
            (p.get("opioid_regular") and not p.get("laxative"), "완하제 없이 마약성 진통제 정기 복용", "opioid_no_laxative"),
            (p.get("megestrol"), "메게스트롤", "megestrol"),
            (p["n_medications"] >= 10, "약물 10개 이상 복용", "meds_10"),
        )
        for hit, label, key in checks:
            if hit:
                r.add(label, k[key])
        r.score = sum(f.value for f in r.factors)
        self.apply_bands(r)
