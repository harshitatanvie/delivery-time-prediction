"""FastAPI application entrypoint with lifespan model loading and exception handlers."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.config import get_settings
from backend.app.database.session import Base, get_engine
from backend.app.routes.api import router
from backend.ml.predict import DeliveryPredictor

logger = logging.getLogger(__name__)


def create_app(
    database_url: str | None = None,
    model_path: Path | None = None,
    metadata_path: Path | None = None,
) -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = get_engine(database_url or settings.database_url)
        Base.metadata.create_all(bind=engine)

        resolved_model = Path(model_path or settings.model_path)
        resolved_meta = Path(metadata_path or settings.model_metadata_path)
        if resolved_model.exists():
            app.state.predictor = DeliveryPredictor(resolved_model, resolved_meta)
            logger.info("Loaded ML model %s from %s", app.state.predictor.best_model_name, resolved_model)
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
    return app


app = create_app()
