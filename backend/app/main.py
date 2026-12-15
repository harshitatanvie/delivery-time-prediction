"""FastAPI application entrypoint with lifespan model loading, background 505k seed, and SPA serving."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.app.config import PROJECT_ROOT, get_settings
from backend.app.database.session import Base, get_engine
from backend.app.routes.api import router
from backend.app.services.cloud_seed import start_cloud_seed
from backend.ml.predict import DeliveryPredictor

logger = logging.getLogger(__name__)


def create_app(
    database_url: str | None = None,
    model_path: Path | None = None,
    metadata_path: Path | None = None,
    auto_seed: bool | None = None,
) -> FastAPI:
    settings = get_settings()
    resolved_db_url = database_url or settings.normalized_database_url
    should_auto_seed = (database_url is None and settings.auto_seed_on_empty_db) if auto_seed is None else auto_seed

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = get_engine(resolved_db_url)
        Base.metadata.create_all(bind=engine)

        resolved_model = Path(model_path or settings.model_path)
        resolved_meta = Path(metadata_path or settings.model_metadata_path)
        if resolved_model.exists():
            app.state.predictor = DeliveryPredictor(resolved_model, resolved_meta)
            logger.info("Loaded ML model %s from %s", app.state.predictor.best_model_name, resolved_model)
            if should_auto_seed:
                start_cloud_seed(resolved_db_url, app.state.predictor)
        else:
            app.state.predictor = None
            logger.warning("ML model not found at %s", resolved_model)

        yield

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Classical ML delivery time prediction API backed by PostgreSQL. "
            "Trained on a reproducible synthetic dataset for Track B."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "path": request.url.path},
        )

    app.include_router(router)

    dist_dir = PROJECT_ROOT / "frontend" / "dist"
    assets_dir = dist_dir / "assets"
    if dist_dir.exists() and assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="frontend-assets")

        @app.get("/", include_in_schema=False)
        def serve_spa_root():
            return FileResponse(dist_dir / "index.html")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa_fallback(full_path: str):
            reserved = {"health", "version", "predict", "predictions", "metrics", "deliveries", "docs", "redoc", "openapi.json"}
            if full_path.split("/")[0] in reserved:
                raise HTTPException(status_code=404, detail="Not found")
            candidate = dist_dir / full_path
            if candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(dist_dir / "index.html")

    return app


app = create_app()
