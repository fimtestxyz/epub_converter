"""
FastAPI route definitions.

Endpoints:
  POST /convert          — Upload an EPUB, queue a background conversion job
  GET  /status/{job_id}  — Poll job status and progress
  GET  /download/{job_id}— Stream the converted Markdown file
  DELETE /jobs/{job_id}  — Cancel / clean up a job (best-effort)
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException, UploadFile, File
from fastapi.responses import FileResponse

from backend.schemas import ConvertResponse, JobStatus, StatusResponse
from backend.storage import (
    generate_job_id,
    get_output_path,
    save_upload,
    validate_epub,
)
from backend.job_store import get_job, create_job, delete_job_record
from backend.worker import background_convert

logger = logging.getLogger(__name__)
router = APIRouter()


# ---------------------------------------------------------------------------
# POST /convert
# ---------------------------------------------------------------------------

@router.post(
    "/convert",
    response_model=ConvertResponse,
    status_code=202,
    summary="Upload an EPUB and start conversion",
)
async def convert_epub(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="EPUB file to convert"),
) -> ConvertResponse:
    """
    Accepts an EPUB upload, validates it, saves it to temp storage,
    and enqueues a background Celery conversion task.

    Returns a `job_id` which can be used to poll `/status/{job_id}`.
    """
    raw = await file.read()

    # Security validation
    try:
        validate_epub(raw, file.filename or "upload.epub")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    job_id = generate_job_id()
    epub_path = save_upload(job_id, file.filename or "upload.epub", raw)
    create_job(job_id, file.filename or "upload.epub")

    # Dispatch Celery task
    background_convert.delay(job_id, str(epub_path))

    logger.info("Queued job %s for file %s", job_id, file.filename)
    return ConvertResponse(
        job_id=job_id,
        filename=file.filename or "upload.epub",
        status=JobStatus.PENDING,
        message="Conversion queued successfully",
    )


# ---------------------------------------------------------------------------
# GET /status/{job_id}
# ---------------------------------------------------------------------------

@router.get(
    "/status/{job_id}",
    response_model=StatusResponse,
    summary="Poll conversion job status",
)
async def get_status(job_id: str) -> StatusResponse:
    """
    Returns the current status and progress (0–100%) of a conversion job.

    Status values: `pending` → `processing` → `done` | `failed`
    """
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")

    from datetime import datetime, timezone
    return StatusResponse(
        job_id=job["job_id"],
        status=JobStatus(job["status"]),
        progress=job["progress"],
        message=job["message"],
        created_at=datetime.fromisoformat(job["created_at"]),
        updated_at=datetime.fromisoformat(job["updated_at"]),
        download_url=job.get("download_url"),
        chapter_count=job.get("chapter_count"),
        image_count=job.get("image_count"),
        title=job.get("title"),
        author=job.get("author"),
    )


# ---------------------------------------------------------------------------
# GET /download/{job_id}
# ---------------------------------------------------------------------------

@router.get(
    "/download/{job_id}",
    summary="Download the converted Markdown file",
)
async def download_markdown(job_id: str) -> FileResponse:
    """
    Streams the converted Markdown file for a completed job.

    Returns 404 if job not found, 409 if conversion is not yet complete.
    """
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")
    if job["status"] != "done":
        raise HTTPException(
            status_code=409,
            detail=f"Job is not complete yet (status: {job['status']})",
        )

    out_path = get_output_path(job_id)
    if not out_path.exists():
        raise HTTPException(status_code=404, detail="Output file not found on disk")

    # Use the original EPUB name as the download filename
    stem = Path(job["filename"]).stem
    download_name = f"{stem}.md"

    return FileResponse(
        path=str(out_path),
        media_type="text/markdown",
        filename=download_name,
    )


# ---------------------------------------------------------------------------
# DELETE /jobs/{job_id}
# ---------------------------------------------------------------------------

@router.delete(
    "/jobs/{job_id}",
    status_code=204,
    summary="Cancel or clean up a conversion job",
)
async def delete_job(job_id: str) -> None:
    """
    Removes job records and any associated temp files.
    Best-effort: running Celery tasks are revoked but may not stop immediately.
    """
    from backend.storage import UPLOAD_DIR, OUTPUT_DIR
    import shutil

    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")

    # Revoke Celery task if still running
    from backend.worker import celery_app
    celery_app.control.revoke(job_id, terminate=True, signal="SIGKILL")

    # Remove temp files
    for base in (UPLOAD_DIR, OUTPUT_DIR):
        job_dir = base / job_id
        if job_dir.exists():
            shutil.rmtree(job_dir, ignore_errors=True)

    # Remove from job store
    delete_job_record(job_id)
    logger.info("Deleted job %s", job_id)
