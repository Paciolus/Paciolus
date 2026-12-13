"""
Paciolus API — Excel input templates (Sprint 941)

GET /templates/{tool}.xlsx — public, rate limited, no sign-in. Returns a blank
input template for the tool, built in memory from the tool's own column
definitions (``shared/input_templates.py``). Nothing is stored.
"""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from shared.input_templates import XLSX_MEDIA_TYPE, get_template, template_bytes
from shared.rate_limits import limiter

router = APIRouter(prefix="/templates", tags=["templates"])


@router.get(
    "/{tool}.xlsx",
    response_class=Response,
    responses={
        200: {"content": {XLSX_MEDIA_TYPE: {}}, "description": "The blank .xlsx input template."},
        404: {"description": "No template for this tool."},
    },
)
@limiter.limit("30/minute")
def download_input_template(request: Request, tool: str) -> Response:
    """Download the Excel input template for a tool. Public endpoint — no auth required."""
    template = get_template(tool)
    content = template_bytes(tool) if template is not None else None
    if template is None or content is None:
        raise HTTPException(status_code=404, detail="No input template for this tool.")
    return Response(
        content=content,
        media_type=XLSX_MEDIA_TYPE,
        headers={
            "Content-Disposition": f'attachment; filename="{template.filename}"',
            "Cache-Control": "public, max-age=3600",
        },
    )
