from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from togetherly.persistence.database import create_session_factory, open_engine
from togetherly.services.management import AccountConflict


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    engine = open_engine(app.state.database_path)
    app.state.sessions = create_session_factory(engine)
    try:
        yield
    finally:
        engine.dispose()


def error(status: int, code: str) -> JSONResponse:
    return JSONResponse(
        {"detail": code}, status_code=status, headers={"Cache-Control": "no-store"}
    )


def install_guards(app: FastAPI) -> None:
    @app.middleware("http")
    async def local_api(request: Request, call_next):
        if not request.url.path.startswith("/api/"):
            return await call_next(request)
        if request.url.hostname not in {"localhost", "127.0.0.1", "::1", "testserver"}:
            return error(403, "invalid_origin")
        if request.method not in {"GET", "HEAD"}:
            origin = request.headers.get("origin")
            if (
                origin is not None
                and origin != f"{request.url.scheme}://{request.headers['host']}"
            ) or request.headers.get("sec-fetch-site", "same-origin") not in {
                "same-origin",
                "none",
            }:
                return error(403, "invalid_origin")
            content_type = (
                request.headers.get("content-type", "").split(";")[0].strip().lower()
            )
            allowed = (
                {"application/octet-stream", "text/csv"}
                if request.url.path.rstrip("/").endswith("/imports")
                else {"application/json"}
            )
            if content_type not in allowed:
                return error(415, "invalid_type")
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    @app.exception_handler(ValueError)
    async def invalid(request: Request, exc: Exception):
        return error(422, "invalid_input")

    @app.exception_handler(LookupError)
    async def missing(request: Request, exc: Exception):
        return error(404, "not_found")

    @app.exception_handler(AccountConflict)
    async def conflict(request: Request, exc: AccountConflict):
        return error(409, str(exc))

    @app.exception_handler(SQLAlchemyError)
    async def failed(request: Request, exc: Exception):
        return error(500, "persistence_failure")
