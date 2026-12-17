"""비공개 매개변수 (예측모델 계수, 약물 위해 점수표)"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "private" / "parameters.json"
MISSING = "계수와 점수표가 포함되지 않은 구성입니다."


@lru_cache
def load() -> dict[str, Any]:
    path = Path(os.environ.get("PARAMS_FILE") or DEFAULT_PATH)
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def risk(model_id: str) -> dict[str, Any]:
    return load().get("risk", {}).get(model_id) or {}


def drs() -> dict[str, Any]:
    return load().get("drs") or {}
