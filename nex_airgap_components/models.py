"""
models.py - DPv2-IS Pydantic Schemas, Enums & Typed Contracts for Airgap Engine.
"""
from __future__ import annotations

from enum import Enum
from typing import Annotated, Any, Dict, List, Optional, Union
from pydantic import BaseModel, ConfigDict, Field

OPENAI_STRICT_CONFIG = ConfigDict(
    extra="forbid",
    populate_by_name=True,
    validate_assignment=True,
    json_schema_extra={"additionalProperties": False},
)


class ReceiptStatusTag(str, Enum):
    SUCCESS = "SUCCESS"
    ERROR = "ERROR"
    TRUNCATED = "TRUNCATED"


class AirgapReceipt(BaseModel):
    model_config = OPENAI_STRICT_CONFIG
    status: Annotated[ReceiptStatusTag, Field(..., description="Execution status.")]
    vfs_path: Annotated[Union[str, None], Field(..., description="Target VFS path or null.")]
    sha256_digest: Annotated[Union[str, None], Field(..., description="SHA-256 digest of payload.")]
    bytes_processed: Annotated[int, Field(..., ge=0, description="Total bytes processed.")]
    duration_ms: Annotated[float, Field(..., ge=0.0, description="Execution duration in milliseconds.")]
    error_message: Annotated[Union[str, None], Field(..., description="Error trace or null.")]


class SliceReceipt(BaseModel):
    model_config = OPENAI_STRICT_CONFIG
    vfs_path: Annotated[str, Field(..., description="Target VFS file path.")]
    total_lines: Annotated[int, Field(..., ge=0, description="Total line count in file.")]
    window_start: Annotated[int, Field(..., ge=1, description="1-based starting line number.")]
    window_end: Annotated[int, Field(..., ge=0, description="1-based ending line number.")]
    content: Annotated[str, Field(..., description="Bounded text content (strictly <= 4,000 characters).")]
    is_truncated: Annotated[bool, Field(..., description="True if content hit the 4,000-character ceiling.")]


class GrepMatch(BaseModel):
    model_config = OPENAI_STRICT_CONFIG
    line_num: Annotated[int, Field(..., ge=1, description="1-based line number.")]
    text: Annotated[str, Field(..., description="Matching line excerpt.")]


class GrepReceipt(BaseModel):
    model_config = OPENAI_STRICT_CONFIG
    vfs_path: Annotated[str, Field(..., description="Target VFS file path.")]
    pattern: Annotated[str, Field(..., description="Applied regex pattern.")]
    match_count: Annotated[int, Field(..., ge=0, description="Total matches found.")]
    matches: Annotated[List[GrepMatch], Field(..., description="Ordered list of matches.")]


class VfsFileListReceipt(BaseModel):
    model_config = OPENAI_STRICT_CONFIG
    active_branch: Annotated[str, Field(..., description="Active working branch.")]
    total_files: Annotated[int, Field(..., ge=0, description="Total files tracked.")]
    files: Annotated[List[str], Field(..., description="List of relative VFS paths.")]
    checkpoints: Annotated[List[str], Field(..., description="Available snapshot tags.")]
    branches: Annotated[List[str], Field(..., description="Available branches.")]


AirgapReceipt.model_rebuild()
SliceReceipt.model_rebuild()
GrepMatch.model_rebuild()
GrepReceipt.model_rebuild()
VfsFileListReceipt.model_rebuild()
