"""등록된 세부 서비스"""
from .base import ServiceModule
from .cases.service import CasesService
from .consult.service import ConsultService
from .drs.service import DrsService
from .intake.service import IntakeService
from .risk.service import RiskService

SERVICES: tuple[ServiceModule, ...] = (IntakeService(), RiskService(), DrsService(), CasesService(), ConsultService())

_BY_ID = {s.id: s for s in SERVICES}


def get_service(service_id: str) -> ServiceModule | None:
    return _BY_ID.get(service_id)
