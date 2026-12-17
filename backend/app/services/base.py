"""세부 서비스 공통 규격"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from fastapi import APIRouter


class ServiceInputError(Exception):
    """기록으로 저장할 수 없는 입력"""

    def __init__(self, messages: list[str]):
        super().__init__(" ".join(messages))
        self.messages = messages


@dataclass
class RecordContent:
    """서비스가 만들어 플랫폼에 넘기는 기록 한 건의 내용"""

    inputs: dict[str, Any]
    results: dict[str, Any]
    summary: dict[str, Any]
    display: list[dict[str, str]] = field(default_factory=list)
    engine_version: str = ""


class ServiceModule:
    id = ""
    title = ""
    description = ""
    path = ""
    status = "available"
    external_url: str | None = None
    router: APIRouter | None = None
    has_records = False
    listed = True

    def build_record(self, payload: dict[str, Any]) -> RecordContent:
        raise NotImplementedError

    def describe(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "path": self.path,
            "status": self.status,
            "external_url": self.external_url,
        }
