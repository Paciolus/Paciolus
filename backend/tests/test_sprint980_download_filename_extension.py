"""Sprint 980: export filenames drop the uploaded file's own extension.

Seen 2026-12-13 (Sprint 949): the TB diagnostic PDF downloaded as
``sample_tb_demo.xlsx_Diagnostic_<timestamp>.pdf``.
"""

import re

import pytest

from shared.file_formats import FORMAT_PROFILES
from shared.filenames import safe_download_filename

STAMP = r"\d{8}_\d{6}"


@pytest.mark.parametrize(
    "raw_name",
    ["sample_tb_demo.xlsx", "sample_tb_demo.XLSX", "sample_tb_demo.csv", "sample_tb_demo.qbo", "sample_tb_demo.pdf"],
)
def test_upload_extension_is_dropped(raw_name):
    name = safe_download_filename(raw_name, "Diagnostic", "pdf")
    assert re.fullmatch(rf"sample_tb_demo_Diagnostic_{STAMP}\.pdf", name), name


def test_every_upload_format_extension_is_dropped():
    for profile in FORMAT_PROFILES.values():
        for extension in profile.extensions:
            name = safe_download_filename(f"ledger{extension}", "Memo", "pdf")
            assert name.startswith("ledger_Memo_"), (extension, name)


def test_only_the_last_extension_is_dropped():
    name = safe_download_filename("tb.v2.final.xlsx", "Diagnostic", "pdf")
    assert re.fullmatch(rf"tb\.v2\.final_Diagnostic_{STAMP}\.pdf", name), name


def test_a_name_without_an_upload_extension_is_kept():
    assert safe_download_filename("Q4.2025", "TB", "csv").startswith("Q4.2025_TB_")
    assert safe_download_filename("Acme Corp", "TB", "csv").startswith("AcmeCorp_TB_")


def test_a_bare_extension_or_empty_name_still_gives_a_name():
    assert safe_download_filename(".xlsx", "TB", "csv").startswith(".xlsx_TB_")
    assert safe_download_filename("", "TB", "csv").startswith("Export_TB_")
