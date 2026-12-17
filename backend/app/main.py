"""통합약물관리 플랫폼 서버"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import get_settings
from .db import get_engine
from .platform import admin, auth, medications, notices, patients, signup
from .services import SERVICES


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    if not settings.is_prod:
        from .cli import migrate

        migrate()
    yield


_DOCS = os.environ.get("API_DOCS") == "1"
app = FastAPI(
    title="통합약물관리 플랫폼",
    docs_url="/api/docs" if _DOCS else None,
    openapi_url="/api/openapi.json" if _DOCS else None,
    redoc_url=None,
    lifespan=lifespan,
)

MAX_BODY_BYTES = 128 * 1024

_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self'; "
    "img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; "
    "form-action 'self'; frame-ancestors 'none'"
)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method in ("POST", "PUT", "PATCH"):
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return JSONResponse({"detail": ["요청 크기를 알 수 없습니다."]}, status_code=411)
        if int(length) > MAX_BODY_BYTES:
            return JSONResponse({"detail": ["요청이 너무 큽니다."]}, status_code=413)

    response = await call_next(request)
    path = request.url.path
    headers = response.headers
    headers["X-Content-Type-Options"] = "nosniff"
    headers["X-Frame-Options"] = "DENY"
    headers["Referrer-Policy"] = "no-referrer"
    headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if not path.startswith(("/api/docs", "/api/openapi.json")):
        headers["Content-Security-Policy"] = _CSP
    if path.startswith("/api/"):
        headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse({"detail": ["요청 형식이 올바르지 않습니다."]}, status_code=422)


@app.get("/api/health")
def health() -> dict[str, Any]:
    with get_engine().connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok", "services": len(SERVICES)}


app.include_router(auth.router)
app.include_router(patients.router)
app.include_router(admin.router)
app.include_router(signup.router)
app.include_router(medications.router)
app.include_router(notices.router)
for _service in SERVICES:
    if _service.router is not None:
        app.include_router(_service.router)


class _Frontend(StaticFiles):
    """빌드된 화면 파일"""

    async def get_response(self, path: str, scope):
        path = path.replace("\\", "/")
        try:
            response = await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            looks_like_file = "." in path.rsplit("/", 1)[-1]
            if exc.status_code != 404 or path.startswith(("api/", "assets/")) or looks_like_file:
                raise
            response = await super().get_response("index.html", scope)
        if path.startswith("assets/"):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            response.headers["Cache-Control"] = "no-cache"
        return response


_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _DIST.is_dir():
    app.mount("/", _Frontend(directory=_DIST, html=True), name="frontend")
