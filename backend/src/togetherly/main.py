import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from togetherly.api import expenses, management, records, runtime
from togetherly.api.health import router
from togetherly.persistence.database import database_path


def create_app(static_dir: Path | None = None) -> FastAPI:
    app = FastAPI(
        lifespan=runtime.lifespan, title="Togetherly", docs_url=None, redoc_url=None
    )
    app.state.database_path = database_path()
    app.include_router(router, prefix="/api")
    runtime.install_guards(app)
    app.include_router(management.router, prefix="/api")
    app.include_router(records.router, prefix="/api")
    app.include_router(expenses.router, prefix="/api")

    if static_dir:
        app.mount("/assets", StaticFiles(directory=static_dir / "assets"))

        @app.get("/{path:path}", include_in_schema=False)
        def frontend(path: str, request: Request) -> FileResponse:
            if path.split("/")[0] == "api" or (
                path and "text/html" not in request.headers.get("accept", "")
            ):
                raise HTTPException(404)
            return FileResponse(static_dir / "index.html")

    return app


static_root = os.getenv("STATIC_DIR")
app = create_app(Path(static_root) if static_root else None)
