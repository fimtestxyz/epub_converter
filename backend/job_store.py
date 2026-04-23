"""
Redis-backed job store for tracking conversion status.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

import redis

import logging

logger = logging.getLogger(__name__)

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
JOB_TTL = int(os.getenv("JOB_TTL_SECONDS", 3600))
JOB_PREFIX = "epub_job:"

# Global redis client
_redis_client = redis.from_url(REDIS_URL, decode_responses=True)


def get_job(job_id: str) -> dict[str, Any] | None:
    """Retrieves a job record from Redis."""
    try:
        data = _redis_client.get(f"{JOB_PREFIX}{job_id}")
        if data:
            return json.loads(data)
    except Exception as exc:
        logger.error("Failed to get job %s from Redis: %s", job_id, exc)
    return None


def create_job(job_id: str, filename: str) -> dict[str, Any]:
    """Creates a new job record in Redis with 'pending' status."""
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
    try:
        _redis_client.set(
            f"{JOB_PREFIX}{job_id}",
            json.dumps(record),
            ex=JOB_TTL
        )
    except Exception as exc:
        logger.error("Failed to create job %s in Redis: %s", job_id, exc)
    return record


def update_job(job_id: str, **kwargs) -> None:
    """Updates specific fields of an existing job record."""
    record = get_job(job_id)
    if not record:
        logger.warning("Attempted to update non-existent job %s. Re-creating.", job_id)
        record = {
            "job_id": job_id,
            "status": "processing",
            "progress": 0,
            "message": "Re-created missing record",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    
    record.update(kwargs)
    record["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    try:
        _redis_client.set(
            f"{JOB_PREFIX}{job_id}",
            json.dumps(record),
            ex=JOB_TTL
        )
    except Exception as exc:
        logger.error("Failed to update job %s in Redis: %s", job_id, exc)


def delete_job_record(job_id: str) -> bool:
    """Deletes a job record from Redis."""
    try:
        return bool(_redis_client.delete(f"{JOB_PREFIX}{job_id}"))
    except Exception as exc:
        logger.error("Failed to delete job %s from Redis: %s", job_id, exc)
        return False
