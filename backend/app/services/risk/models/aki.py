"""고령 외래환자 급성 신손상(AKI) 위험 점수"""
from ..core import Patient, Result, RiskModel


class AkiOlderOutpatient(RiskModel):
    id = "aki_older"
    title = "급성 신손상"
    outcome = "급성 신손상(AKI) 신규 발생"
    horizon = "1개월"
    population = "65세 이상 외래환자"
    method = "로지스틱 회귀 기반 점수 (12개 변수)"
    performance = "AUROC 0.720 (검증 코호트)"
    citation = "Lee MY, Heo KN, Lee S, Ah YM, Shin J, Lee JY. Arch Gerontol Geriatr. 2024;120:105332."
    doi = "10.1016/j.archger.2024.105332"
    min_age = 65
    fields = (
        "age", "sex", "hx_aki", "aki_recent", "dialysis_esrd", "cerebrovascular", "dementia", "uti",
        "beta_blocker", "aminoglycoside", "contrast_iodinated", "ppi",
        "raasi", "nsaid", "diuretic_loop", "diuretic_thiazide", "diuretic_k_sparing",
    )
    caveats = (
        "외래환자 청구자료로 개발된 모델이며 입원환자에서는 검증되지 않았습니다.",
        "동반질환은 최근 6개월 기준입니다. 약물은 최근 1개월 내 사용 기준입니다 "
        "(장기 사용 약물 7일 이상, 조영제 등 단기 사용 약물 1일 이상).",
        "최근 3개월 이내 급성 신손상 환자와 투석·말기 신부전 환자는 모델 개발 대상에서 제외되었습니다.",
        "조영제는 논문 표에 'ionic'으로 적혀 있으나, 보충자료에서 요오드 조영제 사용의 대부분(46,541건 중 "
        "46,400건)이 '저삼투성'으로 분류되어 있어 요오드 조영제 전체를 삼투압으로 나눈 것으로 해석했습니다.",
    )

    def exclusions(self, p: Patient) -> list[str]:
        reasons = []
        if p.get("aki_recent"):
            reasons.append("최근 3개월 이내 급성 신손상 환자는 모델 개발 대상에서 제외됨 (새로 발생하는 급성 신손상을 예측하는 모델)")
        if p.get("dialysis_esrd"):
            reasons.append("투석 또는 말기 신부전 환자는 모델 개발 대상에서 제외됨")
        return reasons

    def compute(self, p: Patient, r: Result) -> None:
        k = self.k["points"]
        age = p["age"]
        if age >= 75:
            r.add("75세 이상", k["age_75"])
        elif age >= 70:
            r.add("70–74세", k["age_70"])
        if p["sex"] == "M":
            r.add("남성", k["male"])
        for key, label in (
            ("hx_aki", "급성 신손상 병력"),
            ("cerebrovascular", "뇌혈관질환"),
            ("dementia", "치매"),
            ("uti", "요로감염"),
            ("beta_blocker", "베타차단제"),
            ("aminoglycoside", "아미노글리코사이드"),
            ("ppi", "PPI"),
        ):
            if p.get(key):
                r.add(label, k[key])

        contrast = p.get("contrast_iodinated", "none")
        if contrast == "low":
            r.add("저삼투성 요오드 조영제", k["contrast_low"])
        elif contrast == "high":
            r.add("고삼투성 요오드 조영제", k["contrast_high"])

        loop = bool(p.get("diuretic_loop"))
        thiazide = bool(p.get("diuretic_thiazide"))
        k_sparing = bool(p.get("diuretic_k_sparing"))
        any_diuretic = loop or thiazide or k_sparing

        if p.get("raasi"):
            partners = int(any_diuretic) + int(bool(p.get("nsaid")))
            if partners == 1:
                r.add("RAAS 억제제 + 이뇨제 또는 NSAID", k["raasi_one"])
            elif partners == 2:
                r.add("RAAS 억제제 + 이뇨제 + NSAID", k["raasi_two"])

        if loop and thiazide and k_sparing:
            r.add("루프 + 티아지드 + 칼륨보존 이뇨제", k["diuretic_three"])
        elif loop and (thiazide or k_sparing):
            r.add("루프 이뇨제 + 다른 이뇨제 1종", k["diuretic_two"])
        elif loop:
            r.add("루프 이뇨제 단독", k["loop_only"])

        r.score = sum(f.value for f in r.factors)
        self.apply_bands(r)
