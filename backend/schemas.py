"""
Pydantic schemas for request/response validation.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"


class ConvertResponse(BaseModel):
    """Returned immediately after a file is uploaded."""
    job_id: str
    filename: str
    status: JobStatus = JobStatus.PENDING
    message: str = "Conversion queued"


class StatusResponse(BaseModel):
    """Returned by the polling endpoint."""
    job_id: str
    status: JobStatus
    progress: int = Field(ge=0, le=100, description="Completion percentage")
    message: str = ""
    created_at: datetime
    updated_at: datetime
    # Only populated when status == DONE
    download_url: Optional[str] = None
    chapter_count: Optional[int] = None
    image_count: Optional[int] = None
    title: Optional[str] = None
    author: Optional[str] = None


class ErrorResponse(BaseModel):
    detail: str
