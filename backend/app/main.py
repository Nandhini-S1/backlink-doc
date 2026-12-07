from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.app.api import (
    routes_dashboard_settings,
    routes_firebase,
    routes_generation,
    routes_projects,
    routes_prompts,
)
from backend.app.core.config import LOGOS_DIR, ROOT_DIR, ensure_runtime_directories, get_settings
from backend.app.database.seed import init_db_and_seed
from backend.app.database.session import SessionLocal


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_runtime_directories()
    db = SessionLocal()
    try:
        init_db_and_seed(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    ensure_runtime_directories()

    app = FastAPI(
        title="Backlink Content Studio API",
        version="1.0.0",
        description="Local-first SEO backlink content generation and D-drive automation API.",
        lifespan=lifespan,
    )

    # Support comma-separated FRONTEND_ORIGIN values for live deployments
    extra_origins = [o.strip() for o in (settings.frontend_origin or "").split(",") if o.strip()]
    allowed_origins = [
        *extra_origins,
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(dict.fromkeys(allowed_origins)),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.mount("/api/logos", StaticFiles(directory=str(LOGOS_DIR)), name="logos")

    app.include_router(routes_projects.router)
    app.include_router(routes_prompts.router)
    app.include_router(routes_generation.router)
    app.include_router(routes_dashboard_settings.router)
    app.include_router(routes_firebase.router)

    @app.get("/api/health")
    def health_check() -> dict[str, str]:
        return {"status": "ok", "app": settings.app_name}

    frontend_dist = ROOT_DIR / "frontend" / "dist"
    if frontend_dist.exists():
        assets_dir = frontend_dist / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="API route not found")
            candidate = frontend_dist / full_path
            if full_path and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(frontend_dist / "index.html")

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logging.exception("Unhandled backend error: %s", exc)
        return JSONResponse(status_code=500, content={"detail": f"Internal server error: {exc}"})

    return app


app = create_app()
