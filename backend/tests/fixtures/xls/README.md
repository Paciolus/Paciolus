# Legacy Excel (.xls) test workbooks

Genuine BIFF8 workbooks, written by `scripts/generate_xls_fixtures.py` with xlwt
(a dev-only writer listed in `backend/requirements-dev.txt`; application code never
imports it). Each case's content is defined once in that script's `CASES`, so a test
can write the same data as `.xlsx` and compare the two.

| File | Case |
| --- | --- |
| `trial_balance.xls` | Normal trial balance: text account codes with leading zeros, debit and credit numbers, a date column |
| `journal_entries.xls` | Normal ledger for journal entry testing |
| `multi_sheet.xls` | Two data sheets (January, February) and a Summary sheet |
| `empty.xls` | One sheet with no cells |
| `header_only.xls` | A header row and no data rows |
| `formula_injection.xls` | Text cells starting with `=`, `+`, `-` and `@`, and a real formula cell (`C2+C3`) whose cached value is 1234.5 (the formula itself would give 100) |
| `corrupt_truncated.xls` | The first half of `trial_balance.xls` |
| `corrupt_no_workbook_stream.xls` | An OLE container whose only stream is not named `Workbook` |
| `corrupt_xlsx_renamed.xls` | An `.xlsx` saved under a `.xls` name |

Files over a row limit are not committed. Tests write them into `tmp_path` with
`write_rows_xls` and `write_sheets_xls` from the script.

Regenerate (the output is byte-for-byte reproducible):

```
backend/venv/Scripts/python scripts/generate_xls_fixtures.py          # write
backend/venv/Scripts/python scripts/generate_xls_fixtures.py --check  # exit 1 if a file differs
```

`tests/test_xls_fixtures.py` runs `--check`.
