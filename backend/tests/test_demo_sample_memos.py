"""M-5 (Council 2026-12-15; CEO 2026-12-16): the /demo page's sample memo links.

Each link must point to a file in frontend/public/samples, and the page count the
page states must be the file's. Regenerating the samples can change both.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

import pytest
from pypdf import PdfReader

REPO = Path(__file__).resolve().parents[2]
DEMO = REPO / "frontend" / "src" / "app" / "(marketing)" / "demo" / "page.tsx"
PUBLIC = REPO / "frontend" / "public"
ENTRY = re.compile(r"\{ title: '([^']+)', href: '(/samples/[^']+\.pdf)', pages: (\d+) \}")

logging.getLogger("pypdf").setLevel(logging.ERROR)
MEMOS = ENTRY.findall(DEMO.read_text(encoding="utf-8"))


def test_five_headline_memos_are_listed():
    assert [title for title, _, _ in MEMOS] == [
        "Trial Balance Diagnostic",
        "Journal Entry Testing",
        "AP Payment Testing",
        "Revenue Testing",
        "Bank Reconciliation",
    ]


@pytest.mark.parametrize(("title", "href", "pages"), MEMOS, ids=[m[0] for m in MEMOS])
def test_file_exists_and_page_count_is_true(title, href, pages):
    path = PUBLIC / href.lstrip("/")
    assert path.is_file(), f"{title}: {href} is not in frontend/public"
    assert len(PdfReader(path).pages) == int(pages), f"{title}: the page says {pages} pages"


@pytest.mark.parametrize(("title", "href", "pages"), MEMOS, ids=[m[0] for m in MEMOS])
def test_samples_name_only_the_fictional_company(title, href, pages):
    text = " ".join((p.extract_text() or "") for p in PdfReader(PUBLIC / href.lstrip("/")).pages).lower()
    assert "example company" in text or "example_company" in text
    assert "meridian" not in text  # Sprint 972 L-11: no realistic firm name, file names included
