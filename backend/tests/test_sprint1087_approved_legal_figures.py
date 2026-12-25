"""Sprint 1087 (pre-launch order 42, 42E): figures in the approved legal wording.

``test_sprint1069_published_fact_guard.py`` compares the 365-day, 30-day, 2-hour / 30-minute
and 30 daily / 3 monthly figures with their constants. This file covers what has no constant
of its own: the "within 90 days" backup figure (an upper bound on what the retention defaults
produce), the reminder a week before an unverified account is deleted, and the pricing page's
format list, which the Terms refer to instead of listing the formats.
"""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path

import pytest

from shared.file_formats import FORMAT_PROFILES, FileFormat, is_format_enabled
from tests.test_backup_scripts import R2_MAX_DAYS_AFTER_DELETION

REPO = Path(__file__).resolve().parents[2]
TERMS = "frontend/src/app/(marketing)/terms/page.tsx"
PRIVACY = "frontend/src/app/(marketing)/privacy/page.tsx"
DPA = "docs/04-compliance/DATA_PROCESSING_ADDENDUM.md"
PRICING = "frontend/src/domain/pricing.ts"


def _text(rel: str) -> str:
    return " ".join((REPO / rel).read_text(encoding="utf-8").split())


# Every approved sentence that says when deleted data has left the backups.
BACKUP_SENTENCES = [
    (TERMS, r"removed from our database backups within (\d+) days after it is deleted"),
    (TERMS, r"data you delete leaves the backups within (\d+) days"),
    (PRIVACY, r"removed as those backups age out, within (\d+) days of the deletion"),
    (PRIVACY, r"deleted data leaves them within (\d+) days"),
    (DPA, r"removed from database backups within (\d+) days after it is deleted"),
]


@pytest.mark.parametrize(("rel", "pattern"), BACKUP_SENTENCES)
def test_deleted_data_leaves_the_backups_within_the_published_days(rel, pattern):
    """``R2_MAX_DAYS_AFTER_DELETION`` is what the retention defaults produce, simulated in
    ``test_backup_scripts.py``, counted from the deletion (not from a termination)."""
    found = re.findall(pattern, _text(rel))
    assert found == ["90"], f"{rel}: {pattern!r} found {found}"
    assert int(found[0]) >= R2_MAX_DAYS_AFTER_DELETION


def test_the_unverified_reminder_is_sent_the_published_days_before():
    from cleanup_scheduler import UNVERIFIED_DELETION_AFTER, UNVERIFIED_REMINDER_AFTER

    found = re.findall(r"We email you a reminder about (\d+) days before\.", _text(PRIVACY))
    assert len(found) == 1
    assert timedelta(days=int(found[0])) == UNVERIFIED_DELETION_AFTER - UNVERIFIED_REMINDER_AFTER


# How the pricing FAQ names each format.
PRICING_NAMES = {
    FileFormat.CSV: "CSV",
    FileFormat.TSV: "TSV",
    FileFormat.TXT: "TXT",
    FileFormat.XLSX: ".xlsx",
    FileFormat.XLS: ".xls",
    FileFormat.DOCX: ".docx",
    FileFormat.QBO: "QBO",
    FileFormat.OFX: "OFX",
    FileFormat.IIF: "IIF",
    FileFormat.PDF: "PDF",
    FileFormat.ODS: "ODS",
}


def test_the_pricing_page_lists_the_formats_the_terms_refer_to():
    assert "accepting the file formats listed on our pricing page" in _text(TERMS)
    listed = re.search(r"The platform reads these file types: (.*?) The Free plan accepts", _text(PRICING))
    assert listed, "the pricing FAQ no longer lists the accepted file types"
    named = {fmt for fmt, name in PRICING_NAMES.items() if re.search(rf"(?<!\w){re.escape(name)}\b", listed.group(1))}
    enabled = {fmt for fmt, profile in FORMAT_PROFILES.items() if profile.parse_supported and is_format_enabled(fmt)}
    assert named == enabled
