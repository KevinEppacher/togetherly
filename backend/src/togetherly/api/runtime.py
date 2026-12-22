import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import inspect
from sqlalchemy.exc import SQLAlchemyError
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from togetherly.persistence import repositories as repo
from togetherly.persistence.database import create_session_factory, open_engine
from togetherly.services.decisions import classify
from togetherly.services.management import AccountConflict

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    engine = open_engine(app.state.database_path)
    app.state.sessions = create_session_factory(engine)
    try:
        try:
            if inspect(engine).has_table("expense_decisions"):
                with app.state.sessions.begin() as session:
                    repo.reserve_import_writer(session)
                    for home in repo.households(session):
                        classify(session, home.id, reapply=True)
        except (ValueError, SQLAlchemyError, LookupError):
            raise RuntimeError("expense_initialization_failed") from None
        yield
    finally:
        engine.dispose()


def error(status: int, code: str) -> JSONResponse:
    return JSONResponse(
        {"detail": code}, status_code=status, headers={"Cache-Control": "no-store"}
    )


class PrivateErrors:
    """Contain HTTP failures before Starlette re-raises them to the server."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = False

        async def track_start(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, track_start)
        except Exception:  # noqa: BLE001 - prevent server traceback disclosure
            logger.error("internal_error: unexpected HTTP request failure")
            if not started:
                await error(500, "internal_error")(scope, receive, send)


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
        code = str(exc)
        if code not in {"duplicate_iban", "identity_locked"}:
            code = "account_conflict"
        return error(409, code)

    @app.exception_handler(SQLAlchemyError)
    async def failed(request: Request, exc: Exception):
        logger.error("persistence_failure: database operation failed")
        return error(500, "persistence_failure")

    app.add_middleware(PrivateErrors)
