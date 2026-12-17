"""등록된 예측모델 목록"""
from ..core import RiskModel
from .afib import AfibMajorBleeding, AfibThromboembolism
from .aki import AkiOlderOutpatient
from .cancer_ed import CancerEdVisit
from .nsaid_gi import NsaidGiComplication
from .vte import VteMajorBleeding, VteRecurrenceOffTreatment, VteRecurrenceOnTreatment

MODELS: tuple[RiskModel, ...] = (
    AkiOlderOutpatient(),
    NsaidGiComplication(),
    CancerEdVisit(),
    VteRecurrenceOnTreatment(),
    VteMajorBleeding(),
    VteRecurrenceOffTreatment(),
    AfibThromboembolism(),
    AfibMajorBleeding(),
)
