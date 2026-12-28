"""Sprint 1115 (pre-launch order 44, item 44D): the holiday procedure cites no standard.

ISA 240 does not list holiday postings among its journal entry characteristics.
The test description, the methodology page and the user guide say so; the memo's
suggested procedure used to call them an "ISA 240 journal entry fraud risk
indicator". The procedure stays, the attribution goes.
"""

import re
from pathlib import Path

from shared.follow_up_procedures import PROCEDURES

SOURCES_TS = Path(__file__).resolve().parents[2] / "frontend" / "src" / "content" / "methodology-sources.ts"


def _holiday_text() -> str:
    procedures = PROCEDURES["journal_entry_testing"]["holiday_postings"]
    return " ".join(procedures)


def test_holiday_procedure_names_no_standard() -> None:
    assert not re.search(r"\b(ISA|AS|AU-C)\s?\d{3,4}\b|fraud risk indicator", _holiday_text())


def test_holiday_procedure_itself_is_kept() -> None:
    text = _holiday_text()
    assert "documentation supporting business necessity" in text
    assert "per the client's journal entry policy." in text


def test_methodology_page_no_longer_says_the_memo_disagrees() -> None:
    page = SOURCES_TS.read_text(encoding="utf-8")
    assert "the memo describe holiday postings" not in page
    assert "ISA 240 does not list holiday postings" in page
