"""
Celery worker — background conversion task.

Start the worker with:
    uv run celery -A backend.worker worker --loglevel=info

Requires Redis running locally (default: redis://localhost:6379/0).
Override with env var: REDIS_URL=redis://host:port/db
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone

from celery import Celery

logger = logging.getLogger(__name__)

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

celery_app = Celery(
    "epub_converter",
    broker=REDIS_URL,
    backend=REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    # Retry failed tasks once after 10 seconds
    task_acks_late=True,
    task_reject_on_worker_lost=True,
)


# ---------------------------------------------------------------------------
# In-memory job store (dev mode — replace with Redis hash in production)
# ---------------------------------------------------------------------------

# job_id → dict with status, progress, result metadata
_job_store: dict[str, dict] = {}


def get_job(job_id: str) -> dict | None:
    return _job_store.get(job_id)


def create_job(job_id: str, filename: str) -> dict:
    now = datetime.now(timezone.utc)
    record = {
        "job_id": job_id,
        "filename": filename,
        "status": "pending",
        "progress": 0,
        "message": "Queued",
        "created_at": now.isoformat(),
        "updated_at": now.isoformat(),
        "download_url": None,
        "chapter_count": None,
        "image_count": None,
        "title": None,
        "author": None,
    }
    _job_store[job_id] = record
    return record


def _update_job(job_id: str, **kwargs) -> None:
    if job_id in _job_store:
        _job_store[job_id].update(kwargs)
        _job_store[job_id]["updated_at"] = datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Celery task
# ---------------------------------------------------------------------------

@celery_app.task(bind=True, name="epub_converter.background_convert")
def background_convert(self, job_id: str, epub_path: str) -> dict:
    """
    Converts an EPUB file to Markdown in the background.

    Args:
        job_id:    Unique job identifier.
        epub_path: Absolute path to the uploaded EPUB file.

    Returns:
        Dict with job result metadata.
    """
    from backend.converter.epub_converter import EpubConverter
    from backend.storage import save_output

    logger.info("Starting conversion job %s — %s", job_id, epub_path)
    _update_job(job_id, status="processing", progress=5, message="Loading EPUB")
    self.update_state(state="PROGRESS", meta={"progress": 5})

    try:
        _update_job(job_id, progress=15, message="Extracting metadata")
        self.update_state(state="PROGRESS", meta={"progress": 15})

        converter = EpubConverter(epub_path)

        _update_job(job_id, progress=30, message="Parsing chapters")
        self.update_state(state="PROGRESS", meta={"progress": 30})

        result = converter.convert()

        _update_job(job_id, progress=75, message="Saving Markdown output")
        self.update_state(state="PROGRESS", meta={"progress": 75})

        out_path = save_output(job_id, result.markdown)

        _update_job(
            job_id,
            status="done",
            progress=100,
            message="Conversion complete",
            download_url=f"/download/{job_id}",
            chapter_count=result.chapter_count,
            image_count=result.image_count,
            title=result.metadata.title,
            author=result.metadata.creator,
        )

        logger.info(
            "Job %s done — %d chapters, %d images → %s",
            job_id, result.chapter_count, result.image_count, out_path,
        )
        return _job_store[job_id]

    except Exception as exc:
        logger.exception("Job %s failed: %s", job_id, exc)
        _update_job(
            job_id,
            status="failed",
            progress=0,
            message=f"Conversion failed: {exc}",
        )
        raise
