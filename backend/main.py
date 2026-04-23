"""
FastAPI application entrypoint.

Run in development:
    uv run uvicorn backend.main:app --reload --port 8000

Environment variables:
    REDIS_URL           Redis broker URL (default: redis://localhost:6379/0)
    JOB_TTL_SECONDS     Seconds before temp files are auto-cleaned (default: 3600)
    CORS_ORIGINS        Comma-separated allowed origins (default: http://localhost:3000)
"""

from __future__ import annotations

import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes import router
from backend.storage import init_storage

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------

_raw_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000")
CORS_ORIGINS = [o.strip() for o in _raw_origins.split(",")]

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="EPUB → Markdown Converter API",
    description=(
        "Upload EPUB files and receive clean, PageIndex-compatible Markdown "
        "with YAML frontmatter. Conversion runs asynchronously via Celery."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api/v1", tags=["conversion"])


# ---------------------------------------------------------------------------
# Lifecycle
# ---------------------------------------------------------------------------

@app.on_event("startup")
async def startup() -> None:
    init_storage()
    logger.info("EPUB Converter API started. Docs: http://localhost:8000/docs")


@app.on_event("shutdown")
async def shutdown() -> None:
    logger.info("EPUB Converter API shutting down")


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/health", tags=["ops"], summary="Health check")
async def health() -> dict:
    return {"status": "ok", "service": "epub-converter"}
