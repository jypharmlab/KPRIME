"""요청 횟수 제한"""
from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

_hits: dict[str, deque[float]] = defaultdict(deque)


def limit(request: Request, name: str, *, times: int, seconds: int) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    hits = _hits[f"{name}:{ip}"]
    while hits and now - hits[0] > seconds:
        hits.popleft()
    if len(hits) >= times:
        raise HTTPException(status_code=429, detail=["요청이 많습니다. 잠시 뒤에 다시 시도하세요."])
    hits.append(now)


def reset() -> None:
    _hits.clear()
