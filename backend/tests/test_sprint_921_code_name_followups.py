"""Sprint 921: Sprint 916 follow-ups — name-reading on Account Number + Account Name files.

Sprint 916 keyed accounts on the code and gave name-reading engines
'{code} — {name}' labels. Two places still got bare codes:

1. the classification validator (single sheet): CV-5 "inconsistent naming"
   compared names it never received;
2. the multi-sheet consolidated result: the account list, lead sheets and
   population profile classified and labelled "1000" instead of "1000 — Cash".
"""

from __future__ import annotations

import io

import pandas as pd

from audit_engine import audit_trial_balance_multi_sheet, audit_trial_balance_streaming
from column_detector import ACCOUNT_DISPLAY_SEPARATOR as SEP

# Four expense accounts; three share the "Expense" prefix, "Travel costs" does not.
NAMING_ROWS = [
    ("1000", "Cash", 20000, 0),
    ("3000", "Common Stock", 0, 10000),
    ("4000", "Sales Revenue", 0, 20000),
    ("6000", "Expense Salaries", 4000, 0),
    ("6100", "Expense Rent", 3000, 0),
    ("6200", "Expense Utilities", 1000, 0),
    ("6300", "Travel costs", 2000, 0),
]


def _csv(rows: list[tuple[str, str, float, float]], with_codes: bool = True) -> bytes:
    lines = ["Account Number,Account Name,Debit,Credit"] if with_codes else ["Account Name,Debit,Credit"]
    for code, name, dr, cr in rows:
        cells = [code, name, str(dr), str(cr)] if with_codes else [name, str(dr), str(cr)]
        lines.append(",".join(cells))
    return ("\n".join(lines) + "\n").encode()


def _naming_issues(result: dict) -> list[dict]:
    return [i for i in result["classification_quality"]["issues"] if i["issue_type"] == "inconsistent_naming"]


class TestClassificationValidatorReadsNames:
    def test_cv5_flags_the_odd_name_on_a_code_and_name_file(self):
        result = audit_trial_balance_streaming(_csv(NAMING_ROWS), "tb.csv")
        flagged = [i["account_name"] for i in _naming_issues(result)]
        assert flagged == [f"6300{SEP}Travel costs"]

    def test_one_column_file_is_unchanged(self):
        result = audit_trial_balance_streaming(_csv(NAMING_ROWS, with_codes=False), "tb.csv")
        flagged = [i["account_name"] for i in _naming_issues(result)]
        assert flagged == ["Travel costs"]


def _workbook() -> bytes:
    out = io.BytesIO()
    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        pd.DataFrame(
            {
                "Account Number": ["1000", "4000"],
                "Account Name": ["Cash", "Sales Revenue"],
                "Debit": [1000, 0],
                "Credit": [0, 1000],
            }
        ).to_excel(writer, sheet_name="Entity A", index=False)
        pd.DataFrame(
            {
                "Account Number": ["1000", "6000"],
                "Account Name": ["Cash", "Salaries Expense"],
                "Debit": [500, 500],
                "Credit": [0, 1000],
            }
        ).to_excel(writer, sheet_name="Entity B", index=False)
    return out.getvalue()


class TestMultiSheetConsolidationReadsNames:
    def _run(self) -> dict:
        return audit_trial_balance_multi_sheet(
            file_bytes=_workbook(), filename="group.xlsx", selected_sheets=["Entity A", "Entity B"]
        )

    def test_account_list_is_labelled_and_classified_by_name(self):
        accounts = {a["account"]: a for a in self._run()["all_accounts"]}
        assert set(accounts) == {f"1000{SEP}Cash", f"4000{SEP}Sales Revenue", f"6000{SEP}Salaries Expense"}
        assert accounts[f"1000{SEP}Cash"]["type"] == "asset"
        assert accounts[f"4000{SEP}Sales Revenue"]["type"] == "revenue"
        assert accounts[f"6000{SEP}Salaries Expense"]["type"] == "expense"

    def test_same_code_on_two_sheets_still_consolidates(self):
        cash = next(a for a in self._run()["all_accounts"] if a["account"].startswith("1000"))
        assert float(cash["debit"]) == 1500.0

    def test_population_profile_and_lead_sheets_carry_names(self):
        result = self._run()
        top = [t["account"] for t in result["population_profile"]["top_accounts"]]
        assert f"1000{SEP}Cash" in top
        assert "1000" not in top
        grouping = str(result["lead_sheet_grouping"])
        assert f"1000{SEP}Cash" in grouping


def _typed_workbook() -> bytes:
    """A supplied Account Type column must win over the name heuristic (Codex, #408)."""
    out = io.BytesIO()
    rows = {
        "Account Number": ["1500", "3000"],
        "Account Name": ["Director loan", "Common Stock"],
        "Account Type": ["Asset", "Equity"],
        "Debit": [1000, 0],
        "Credit": [0, 1000],
    }
    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        pd.DataFrame(rows).to_excel(writer, sheet_name="Entity A", index=False)
        pd.DataFrame(rows).to_excel(writer, sheet_name="Entity B", index=False)
    return out.getvalue()


class TestMultiSheetKeepsSuppliedAccountTypes:
    def _run(self) -> dict:
        return audit_trial_balance_multi_sheet(
            file_bytes=_typed_workbook(), filename="group.xlsx", selected_sheets=["Entity A", "Entity B"]
        )

    def test_supplied_type_drives_the_account_list(self):
        accounts = {a["account"]: a for a in self._run()["all_accounts"]}
        assert accounts[f"1500{SEP}Director loan"]["type"] == "asset"

    def test_population_profile_agrees_with_category_totals(self):
        result = self._run()
        assert float(result["category_totals"]["total_assets"]) == 2000.0
        strata = {s["account_type"] for s in result["population_profile"]["account_type_stratification"]}
        assert strata == {"Asset", "Equity"}
