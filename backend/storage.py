"""
File storage management.

Handles:
- Secure upload validation (magic bytes / MIME check)
- Temporary storage under tmp/ for development
- Output Markdown file persistence
- Auto-cleanup of expired jobs (configurable TTL)
"""

from __future__ import annotations

import logging
import os
import shutil
import time
import uuid
from pathlib import Path

logger = logging.getLogger(__name__)

# Base tmp directory (relative to project root)
BASE_DIR = Path(__file__).parent.parent
TMP_DIR = BASE_DIR / "tmp"
UPLOAD_DIR = TMP_DIR / "uploads"
OUTPUT_DIR = TMP_DIR / "outputs"

# Maximum allowed EPUB size: 100 MB
MAX_EPUB_SIZE = 100 * 1024 * 1024

# Job TTL in seconds (default 1 hour)
JOB_TTL = int(os.getenv("JOB_TTL_SECONDS", 3600))

# Allowed MIME types
ALLOWED_MIME_TYPES = {
    "application/epub+zip",
    "application/zip",         # Some EPUBs are identified as plain zip
    "application/octet-stream",# Fallback when libmagic not available
}

EPUB_MAGIC = b"PK\x03\x04"  # EPUB/ZIP magic bytes


def init_storage() -> None:
    """Create storage directories if they don't exist."""
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("Storage directories ready: %s", TMP_DIR)


def validate_epub(file_bytes: bytes, filename: str) -> None:
    """
    Validates an uploaded file is a legitimate EPUB.

    Raises:
        ValueError: If the file is too large, has the wrong extension,
                    or fails the magic-bytes check.
    """
    if len(file_bytes) > MAX_EPUB_SIZE:
        raise ValueError(f"File exceeds maximum size of {MAX_EPUB_SIZE // (1024*1024)} MB")

    # Extension check
    ext = Path(filename).suffix.lower()
    if ext != ".epub":
        raise ValueError(f"Invalid file extension '{ext}'. Only .epub files are accepted.")

    # Magic bytes check (EPUB = ZIP container)
    if not file_bytes[:4] == EPUB_MAGIC:
        raise ValueError("File does not appear to be a valid EPUB (bad magic bytes).")

    # Optional: MIME check via python-magic if available
    try:
        import magic
        mime = magic.from_buffer(file_bytes[:2048], mime=True)
        if mime not in ALLOWED_MIME_TYPES:
            raise ValueError(f"Unexpected MIME type '{mime}'. Expected an EPUB/ZIP file.")
    except ImportError:
        logger.debug("python-magic not available; skipping MIME check")


def save_upload(job_id: str, filename: str, file_bytes: bytes) -> Path:
    """
    Persists the uploaded EPUB to tmp/uploads/<job_id>/<filename>.
    Returns the saved file path.
    """
    job_dir = UPLOAD_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    # Sanitise filename (prevent path traversal)
    safe_name = Path(filename).name.replace("..", "").replace("/", "_").replace("\\", "_")
    dest = job_dir / safe_name
    dest.write_bytes(file_bytes)
    logger.info("Saved upload for job %s → %s", job_id, dest)
    return dest


def save_output(job_id: str, markdown: str) -> Path:
    """
    Persists the converted Markdown to tmp/outputs/<job_id>/output.md.
    Returns the saved file path.
    """
    out_dir = OUTPUT_DIR / job_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "output.md"
    out_file.write_text(markdown, encoding="utf-8")
    logger.info("Saved output for job %s → %s", job_id, out_file)
    return out_file


def get_output_path(job_id: str) -> Path:
    """Returns the expected output Markdown path for a job."""
    return OUTPUT_DIR / job_id / "output.md"


def cleanup_expired_jobs() -> int:
    """
    Removes upload and output directories for jobs older than JOB_TTL.
    Returns the number of jobs cleaned up.
    """
    cutoff = time.time() - JOB_TTL
    removed = 0

    for base in (UPLOAD_DIR, OUTPUT_DIR):
        if not base.exists():
            continue
        for job_dir in base.iterdir():
            if job_dir.is_dir():
                mtime = job_dir.stat().st_mtime
                if mtime < cutoff:
                    shutil.rmtree(job_dir, ignore_errors=True)
                    removed += 1
                    logger.info("Cleaned up expired job dir: %s", job_dir)

    return removed


def generate_job_id() -> str:
    return uuid.uuid4().hex
