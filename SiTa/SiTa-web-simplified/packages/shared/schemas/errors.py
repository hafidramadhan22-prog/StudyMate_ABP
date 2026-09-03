"""Shared error format for ALL services (ARCHITECTURE §2, v1.8).

Every non-2xx response body is `ErrorBody`: {"error": {"code", "message", "detail"}}.
Codes are enumerated HERE and nowhere else — a new code = a PR to this file.
"""
from __future__ import annotations

import enum

from pydantic import BaseModel, Field


class ErrorCode(str, enum.Enum):
    VALIDATION_ERROR = "VALIDATION_ERROR"        # request failed schema/semantic validation
    UNKNOWN_DOSEN = "UNKNOWN_DOSEN"              # referenced dosen_id not in payload/DB
    UNKNOWN_ROOM = "UNKNOWN_ROOM"                # referenced room_id not in payload/DB
    WINDOW_INVALID = "WINDOW_INVALID"            # window_end < window_start, or window outside allowed range
    ROUND_LIMIT_EXCEEDED = "ROUND_LIMIT_EXCEEDED"  # negotiation round > 3 (FR-J4-05, v1.7)
    INTERNAL = "INTERNAL"                        # unexpected failure; detail carries a trace id, never a stack


class ErrorInfo(BaseModel):
    code: ErrorCode
    message: str = Field(description="Human-readable, formal Indonesian for user-facing relays")
    detail: dict = Field(default_factory=dict)


class ErrorBody(BaseModel):
    error: ErrorInfo
