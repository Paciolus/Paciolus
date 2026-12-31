"""The notes on how the uploaded file was read, printed the same way in every export.

An analysis returns them with its result: in ``data_quality.detected_issues`` for the testing tools, in
``data_quality.reading_notes`` for a trial balance, in each file's column detection for the bank
reconciliation, and in ``reading_notes`` for statistical sampling. An export prints what the request carries and adds nothing.
"""

from __future__ import annotations

from typing import Any

from shared.safe_paragraph import Paragraph, user_text

NOTES_TITLE = "Notes on the File"


def file_notes(result: dict[str, Any]) -> list[str]:
    """Every note the result carries, once each."""
    data_quality = result.get("data_quality")
    quality = data_quality if isinstance(data_quality, dict) else {}
    notes = [
        *(result.get("reading_notes") or []),
        *(quality.get("reading_notes") or []),
        *(quality.get("detected_issues") or []),
    ]
    for side, file in (("bank_column_detection", "Bank statement"), ("ledger_column_detection", "Ledger")):
        notes += [f"{file}: {note}" for note in (result.get(side) or {}).get("detection_notes") or []]
    return list(dict.fromkeys(str(note) for note in notes if str(note).strip()))


def build_file_notes(
    story: list,
    styles: dict,
    result: dict[str, Any],
    *,
    title_style: str = "MemoBody",
    body_style: str = "MemoBodySmall",
) -> None:
    """The notes as a short list; nothing when there are none."""
    notes = file_notes(result)
    if not notes:
        return
    story.append(Paragraph(f"<b>{NOTES_TITLE}</b>", styles[title_style]))
    for note in notes:
        story.append(Paragraph(f"• {user_text(note)}", styles[body_style]))


def write_file_notes_csv(writer: Any, result: dict[str, Any]) -> None:
    from shared.filenames import sanitize_csv_value

    notes = file_notes(result)
    if not notes:
        return
    writer.writerow([])
    writer.writerow([NOTES_TITLE.upper()])
    for note in notes:
        writer.writerow([sanitize_csv_value(note)])
