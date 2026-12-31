"""
Paciolus API — Shared Response Models
Phase XIX: API Contract Hardening
"""

from pydantic import BaseModel


class SuccessResponse(BaseModel):
    """Standard success response for mutations that return a confirmation."""

    success: bool
    message: str
