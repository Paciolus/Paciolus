"""Upload capabilities.

The frontend kept its own size limit (50 MB), extension list, MIME list and label, and always
offered ODS, while this backend enforces 100 MiB per file and turns ODS off by default
(``FORMAT_ODS_ENABLED``). This public, reference-data endpoint serves the effective values, and
the frontend derives its file pickers, client-side checks, labels and too-large message from it
(``frontend/src/hooks/useUploadCapabilities.ts``).

The row limits are per tool (``shared/row_limits.py``). The
response carries the ledger default, the trial-balance limit as a distinct field, and one entry
per tool that reads an uploaded file; the pricing FAQ and upload copy are written from these.

Logo uploads and shared-export sizes have their own limits for other purposes and are not here.
"""

from __future__ import annotations

from fastapi import APIRouter, Response
from pydantic import BaseModel

from routes.bulk_upload import BULK_MAX_FILES
from security_middleware import MAX_REQUEST_BODY_BYTES
from shared.file_formats import FORMAT_PROFILES, is_format_enabled
from shared.request_limits import RESULTS_BODY_BYTES
from shared.row_limits import DEFAULT_MAX_ROWS, TRIAL_BALANCE, capabilities_rows, max_rows_for
from shared.upload_pipeline import MAX_FILE_SIZE_BYTES, MAX_FILE_SIZE_MB

router = APIRouter(tags=["reference"])


class UploadFormatResponse(BaseModel):
    format: str
    label: str
    extensions: list[str]
    mime_types: list[str]


class ToolRowLimitResponse(BaseModel):
    tool: str
    label: str
    max_rows: int
    # "per file", or "across the selected sheets" for the trial balance
    scope: str


class UploadCapabilitiesResponse(BaseModel):
    max_file_size_bytes: int
    max_file_size_mb: int
    # The row limit of every ledger tool without its own entry below.
    default_max_rows: int
    # The trial balance's limit, counted across the selected sheets. The preflight and the
    # other trial-balance analyses use it too.
    trial_balance_max_rows: int
    row_limits: list[ToolRowLimitResponse]
    bulk_max_files: int
    # The largest file upload request the server accepts (MaxBodySizeMiddleware).
    max_request_body_bytes: int
    # The largest export request it accepts. The browser checks an export against it before sending.
    max_export_request_bytes: int
    formats: list[UploadFormatResponse]


def upload_capabilities() -> UploadCapabilitiesResponse:
    """The limits and the formats this deployment accepts right now."""
    formats = [
        UploadFormatResponse(
            format=fmt.value,
            label=profile.label,
            extensions=sorted(profile.extensions),
            mime_types=sorted(profile.content_types),
        )
        for fmt, profile in FORMAT_PROFILES.items()
        if profile.parse_supported and is_format_enabled(fmt)
    ]
    return UploadCapabilitiesResponse(
        max_file_size_bytes=MAX_FILE_SIZE_BYTES,
        max_file_size_mb=MAX_FILE_SIZE_MB,
        default_max_rows=DEFAULT_MAX_ROWS,
        trial_balance_max_rows=max_rows_for(TRIAL_BALANCE),
        row_limits=[ToolRowLimitResponse.model_validate(row) for row in capabilities_rows()],
        bulk_max_files=BULK_MAX_FILES,
        max_request_body_bytes=MAX_REQUEST_BODY_BYTES,
        max_export_request_bytes=RESULTS_BODY_BYTES,
        formats=formats,
    )


@router.get("/upload/capabilities", response_model=UploadCapabilitiesResponse)
def get_upload_capabilities(response: Response) -> UploadCapabilitiesResponse:
    """Effective upload limits and enabled file formats (public reference data)."""
    response.headers["Cache-Control"] = "public, max-age=300"
    return upload_capabilities()
