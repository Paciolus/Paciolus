"""Response model for ``GET /audit/w2-reconciliation/sources`` and ``GET /audit/form-1099/sources`` — Sprint 860.

Where each built-in statutory figure was read: its value, the authority, the
URL of the IRS document and the sentence that states it, plus the table year's
practitioner sign-off. Built by ``tax_figures_status.figure_sources``.
"""

from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class TaxFigureSourceResponse(_Strict):
    """One statutory figure and where it was read."""

    key: str = Field(description="Stable figure key, e.g. ss_wage_base or '1099-MISC box 1'.")
    label: str
    value: str = Field(description="Exact decimal string; a rate is a fraction (0.062 = 6.2%).")
    display_value: str = Field(description="The figure as its source writes it, e.g. $184,500 or 6.2%.")
    citation: str
    source_url: str
    excerpt: str = Field(description="The sentence in the source that states the figure, quoted.")


class TaxFigureSourcesResponse(_Strict):
    """The figures a run for ``tax_year`` applies, their sources, and the sign-off."""

    tool: Literal["w2_reconciliation", "form_1099"]
    tax_year: int
    figures_from_tax_year: int = Field(description="The table year applied (1099: years before 2025 use 2025).")
    built_in_years: list[int] = Field(description="Every tax year with a built-in table for this tool.")
    sources_read_on: Optional[date]
    signed_off: bool
    signed_off_by: Optional[str]
    signed_off_on: Optional[date]
    sign_off_line: str
    figures: list[TaxFigureSourceResponse]
