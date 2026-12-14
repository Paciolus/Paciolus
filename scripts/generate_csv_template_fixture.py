#!/usr/bin/env python3
"""Write frontend/src/__tests__/fixtures/csv-input-templates.json from backend/shared/input_templates.py.

Sprint 942: SoD, Intercompany, W-2/W-3 and 1099 parse their uploads in the browser
with CSV-only parsers (``frontend/src/components/*/parseCsv.ts``). Their input
templates are defined once, in the backend; this fixture carries each template's
headers, required columns and example rows (as the CSV a user would upload) to the
frontend, where ``src/__tests__/csvInputTemplates.test.ts`` feeds them through the
real parser. The backend test runs ``--check``, so a template change that is not
regenerated fails CI, and a parser change that stops reading a template header
fails the jest test.

    python scripts/generate_csv_template_fixture.py          # write
    python scripts/generate_csv_template_fixture.py --check  # exit 1 if out of date

The example rows are built for a fixed year, so the fixture does not change at New Year.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUTPUT = REPO / "frontend" / "src" / "__tests__" / "fixtures" / "csv-input-templates.json"
FIXTURE_YEAR = 2025
sys.path.insert(0, str(REPO / "backend"))
os.chdir(REPO / "backend")  # the backend reads its .env / config relative to here


def render() -> str:
    from shared.input_templates import all_templates, example_csv

    templates = []
    for t in all_templates():
        if t.input_format != "csv":
            continue
        templates.append(
            {
                "slug": t.slug,
                "tool": t.tool_slug,
                "parser": t.frontend_parser,
                "headers": t.headers,
                "columns": [
                    {"header": c.header, "field": c.field, "kind": c.kind, "required": c.required} for c in t.columns
                ],
                "csv": example_csv(t, FIXTURE_YEAR),
                "rowCount": len(t.example_rows(FIXTURE_YEAR)),
            }
        )
    payload = {
        "_generated": "by scripts/generate_csv_template_fixture.py from backend/shared/input_templates.py - do not edit",
        "templates": templates,
    }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    content = render()
    if "--check" in sys.argv:
        current = OUTPUT.read_text(encoding="utf-8") if OUTPUT.exists() else ""
        if current != content:
            print(f"{OUTPUT.relative_to(REPO)} is out of date. Run: python scripts/generate_csv_template_fixture.py")
            return 1
        print("CSV template fixture is up to date.")
        return 0
    OUTPUT.write_text(content, encoding="utf-8", newline="\n")
    print(f"Wrote {OUTPUT.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
