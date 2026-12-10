"""FastAPI application entry point.

Run locally with::

    uvicorn app.main:app --reload

The scheduled collection job (Milestone 7) will be a separate module
(``python -m app.jobs.run_all``); the web app itself only serves HTTP.
"""

import logging

from fastapi import FastAPI

from app import __version__
from app.config import get_settings
from app.logging_config import configure_logging

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """Application factory: configure settings, logging and routes."""
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="Student Opportunity Radar",
        version=__version__,
        # Interactive API docs are a development aid; keep them out of
        # production deployments.
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/openapi.json",
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        """Liveness probe. Must not reveal secrets or internal details."""
        return {
            "status": "ok",
            "version": __version__,
            "environment": settings.app_env,
        }

    logger.info("application initialised (env=%s)", settings.app_env)
    return app


app = create_app()
