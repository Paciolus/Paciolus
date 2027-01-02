"""The cover page's dark background reaches every edge of the page, whatever the document's layout.

The two kinds of memo have different margins and frame padding. A background placed from assumed margins
left a white strip at the edge of one kind or the other.
"""

from __future__ import annotations

import io

import pdfplumber
import pytest
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Spacer

from shared.report_chrome import CoverBands


@pytest.mark.parametrize("margins", [(54, 72), (54, 54), (30, 100)], ids=["report", "memo", "other"])
@pytest.mark.parametrize("space_before", [0, 20])
def test_background_covers_the_whole_page(margins, space_before):
    side, top = margins
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer, pagesize=letter, leftMargin=side, rightMargin=side, topMargin=top, bottomMargin=top
    )
    document.build([Spacer(1, space_before), CoverBands()])

    with pdfplumber.open(buffer) as pdf:
        page = pdf.pages[0]
        background = max(page.rects, key=lambda rect: rect["width"] * rect["height"])
        assert (background["x0"], background["top"]) == pytest.approx((0, 0), abs=0.01)
        assert (background["x1"], background["bottom"]) == pytest.approx(letter, abs=0.01)
