"""예측모델 공통 구조"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any

from ... import params
from .fields import derive

Patient = dict[str, Any]


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


@dataclass
class Factor:
    """결과에 기여한 요인 하나"""
    label: str
    value: float


@dataclass
class Band:
    """점수 구간별 위험군"""
    level: str
    label: str
    min: int
    max: int | None
    detail: str = ""


@dataclass
class Result:
    id: str
    status: str = "ok"
    reasons: list[str] = field(default_factory=list)
    unmet: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    score: float | None = None
    probability: float | None = None
    risk_level: str | None = None
    risk_label: str | None = None
    risk_detail: str | None = None
    factors: list[Factor] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def add(self, label: str, value: float) -> None:
        if value:
            self.factors.append(Factor(label, value))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class RiskModel:
    id = ""
    title = ""
    outcome = ""
    horizon = ""
    population = ""
    method = ""
    performance = ""
    citation = ""
    doi = ""
    output = "score"
    requires: tuple[str, ...] = ()
    requires_text = ""
    min_age: int | None = None
    fields: tuple[str, ...] = ()
    required: tuple[str, ...] = ()
    caveats: tuple[str, ...] = ()

    @property
    def k(self) -> dict[str, Any]:
        return params.risk(self.id)

    @property
    def available(self) -> bool:
        return bool(self.k)

    @property
    def unavailable_reason(self) -> str:
        return "" if self.k else params.MISSING

    @property
    def bands(self) -> tuple[Band, ...]:
        return tuple(Band(*b) for b in self.k.get("bands", ()))

    @property
    def score_range(self) -> tuple[int, int] | None:
        found = self.k.get("score_range")
        return (found[0], found[1]) if found else None

    def exclusions(self, p: Patient) -> list[str]:
        return []

    def compute(self, p: Patient, r: Result) -> None:
        raise NotImplementedError

    def run(self, patient: Patient) -> Result:
        p = derive(patient)
        r = Result(id=self.id)
        if not self.available:
            r.status, r.reasons = "unavailable", [self.unavailable_reason]
            return r
        reasons: list[str] = []
        age = p.get("age")
        if self.min_age is not None and age is not None and age < self.min_age:
            reasons.append(f"{self.min_age}세 이상 환자 대상")
            r.unmet.append("age")
        unmet = [k for k in self.requires if not p.get(k)]
        if unmet:
            reasons.append(f"{self.requires_text}인 환자 대상")
            r.unmet.extend(unmet)
        if not reasons:
            reasons = self.exclusions(p)
        if reasons:
            r.status, r.reasons = "not_applicable", reasons
            return r
        missing = [k for k in ("age", "sex", *self.required) if p.get(k) is None]
        if missing:
            r.status, r.missing = "missing_input", missing
            return r
        self.compute(p, r)
        return r

    def apply_bands(self, r: Result) -> None:
        for b in self.bands:
            if r.score is not None and r.score >= b.min and (b.max is None or r.score <= b.max):
                r.risk_level, r.risk_label, r.risk_detail = b.level, b.label, b.detail
                return

    def describe(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "outcome": self.outcome,
            "horizon": self.horizon,
            "population": self.population,
            "method": self.method,
            "performance": self.performance,
            "citation": self.citation,
            "doi": self.doi,
            "output": self.output,
            "requires": list(self.requires),
            "requires_text": self.requires_text,
            "min_age": self.min_age,
            "fields": list(self.fields),
            "required": list(self.required),
            "bands": [asdict(b) for b in self.bands],
            "score_min": self.score_range[0] if self.score_range else None,
            "score_max": self.score_range[1] if self.score_range else None,
            "caveats": list(self.caveats),
            "available": self.available,
            "unavailable_reason": self.unavailable_reason,
        }
