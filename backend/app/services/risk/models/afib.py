"""DOAC를 시작한 심방세동 환자의 혈전색전증·주요 출혈 동적 예측모델"""
from ..core import RiskModel

_REASON = (
    "계수는 논문에 공개되어 있으나, 절대 위험 계산에 필요한 기저 누적발생함수 값이 "
    "논문에 수치로 없어 연구실 자료가 필요합니다."
)


class _AfibBase(RiskModel):
    output = "probability"
    horizon = "1년"
    population = "DOAC를 새로 시작한 심방세동 환자"
    method = "Fine–Gray 경쟁위험 모형 (랜드마크 동적 예측)"
    citation = "Heo KN, Jeong J, Shin J, Shin J, Lee HY, Kwon HM, Lee JY. J Am Heart Assoc. 2025;14:e043979."
    doi = "10.1161/JAHA.125.043979"
    requires = ("af", "oral_anticoagulant")
    requires_text = "심방세동으로 DOAC 복용 중"
    available = False
    unavailable_reason = _REASON


class AfibThromboembolism(_AfibBase):
    id = "af_te"
    title = "심방세동 DOAC 복용 중 혈전색전증"
    outcome = "허혈성 뇌졸중 또는 전신 색전증"
    performance = "C-index 0.715 (시간적 검증)"


class AfibMajorBleeding(_AfibBase):
    id = "af_bleed"
    title = "심방세동 DOAC 복용 중 주요 출혈"
    outcome = "주요 출혈"
    performance = "C-index 0.697 (시간적 검증)"
