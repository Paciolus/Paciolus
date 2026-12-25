#!/usr/bin/env python3
"""Write the browser's copy of the export field lists, and the encoder's golden cases.

Sprint 1010 (pre-launch prompt 14, PERF A-02 / B-02): each export request carries only
the fields its generator reads, in the compact form ``backend/shared/export_compact.py``
describes. The field lists live in that module; the browser reads them from

- ``frontend/src/utils/exportSpecs.generated.ts`` (the specs, by route), and its encoder
  (``frontend/src/utils/exportCompaction.ts``) is checked against
- ``frontend/src/__tests__/fixtures/exportCompaction.golden.json``: request bodies and
  the compact form the Python encoder gives them. The frontend test encodes the same
  bodies and must get the same result, so both encoders and the decoder agree.

    python scripts/generate_export_specs_ts.py          # write
    python scripts/generate_export_specs_ts.py --check  # exit 1 if out of date

``backend/tests/test_sprint1010_compact_exports.py`` runs the check.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
SPECS_TS = REPO / "frontend" / "src" / "utils" / "exportSpecs.generated.ts"
GOLDEN = REPO / "frontend" / "src" / "__tests__" / "fixtures" / "exportCompaction.golden.json"
sys.path.insert(0, str(REPO / "backend"))


def _flag(test: str, entry: dict[str, Any] | None, **extra: Any) -> dict[str, Any]:
    return {
        "entry": entry,
        "test_name": test.replace("_", " ").title(),
        "test_key": test,
        "test_tier": "structural",
        "severity": extra.pop("severity", "high"),
        "issue": extra.pop("issue", f"{test} flagged"),
        "confidence": extra.pop("confidence", 0.9),
        "details": extra.pop("details", {"amount": 10}),
        **extra,
    }


def _testing_body(entry_a: dict[str, Any], entry_b: dict[str, Any]) -> dict[str, Any]:
    """Two tests; one row flagged by both; a flag without details; one flag missing a key."""
    without_confidence = _flag("round_amounts", entry_b, severity="low")
    del without_confidence["confidence"]
    return {
        "composite_score": {"score": 12.5, "risk_tier": "moderate", "flags_by_severity": {"high": 2, "low": 1}},
        "test_results": [
            {
                "test_name": "Duplicates",
                "test_key": "duplicates",
                "test_tier": "statistical",
                "entries_flagged": 2,
                "severity": "high",
                "flagged_entries": [
                    _flag(
                        "duplicates", entry_a, details={"partner_count": 3, "pair_group": "R1", "row_numbers": [1, 2]}
                    ),
                    _flag("duplicates", entry_b, details=None, confidence=1),
                ],
            },
            {
                "test_name": "Round Amounts",
                "test_key": "round_amounts",
                "test_tier": "structural",
                "entries_flagged": 2,
                "severity": "low",
                "flagged_entries": [_flag("round_amounts", entry_a, severity="medium"), without_confidence],
                "skipped": False,
            },
            {"test_name": "Empty", "test_key": "empty", "entries_flagged": 0, "flagged_entries": []},
        ],
        "data_quality": {"completeness_score": 100, "field_fill_rates": {"n": 1, "c": 2}},
        "filename": "golden",
    }


def _cases() -> list[dict[str, Any]]:
    from shared.export_compact import build_export_specs

    je_a = {
        "entry_id": "JE-1",
        "posting_date": "2025-01-02",
        "entry_date": "2025-01-01",
        "account": "=Cash",
        "description": "One",
        "debit": 1250.5,
        "credit": 0,
        "posted_by": "u1",
        "row_number": 2,
        "source": "AP",
    }
    je_b = {**je_a, "entry_id": "JE-2", "debit": 0, "credit": 1250.5, "row_number": 3}
    ap_a = {
        "invoice_number": "INV-1",
        "invoice_date": "2025-01-01",
        "payment_date": "2025-01-05",
        "vendor_name": "Acme",
        "vendor_id": "V1",
        "amount": 99.99,
        "check_number": "100",
        "description": "Supplies",
        "row_number": 2,
    }
    ap_b = {**ap_a, "invoice_number": "INV-2", "row_number": 3}
    doc = {"po_number": "PO-1", "vendor": "Acme", "total_amount": 10, "order_date": "2025-01-01", "row_number": 1}
    twm = {
        "summary": {"total_pos": 30, "full_match_count": 2, "risk_assessment": "medium"},
        "full_matches": [
            {
                "po": doc,
                "invoice": {"invoice_number": "I-1", "vendor": "Acme", "total_amount": 10, "row_number": 1},
                "receipt": {"receipt_number": "R-1", "total_amount": 10, "row_number": 1},
                "match_type": "exact",
                "match_confidence": 1,
                "variances": [],
            },
            {
                "po": doc,
                "invoice": None,
                "receipt": None,
                "match_type": "fuzzy",
                "match_confidence": 0.8,
                "variances": [{"field": "amount", "variance_amount": 2, "variance_pct": 0.1, "severity": "high"}],
            },
        ],
        "partial_matches": [
            {
                "po": doc,
                "invoice": None,
                "receipt": None,
                "match_type": "partial",
                "match_confidence": 0.5,
                "variances": [],
            }
        ],
        "unmatched_pos": [{"document": {**doc, "po_number": f"PO-{i}"}, "reason": "no invoice"} for i in range(25)],
        "unmatched_invoices": [],
        "unmatched_receipts": [{"document": {"receipt_number": "R-9", "vendor": "B", "total_amount": 1}}],
        "variances": [
            {
                "field": "amount",
                "variance_amount": 2,
                "variance_pct": 0.1,
                "severity": "high",
                "po_number": "PO-1",
                "vendor": "Acme",
                "po_value": 10,
                "invoice_value": 12,
                "receipt_value": None,
            }
        ],
        "config": {"amount_tolerance": 0.01},
        "filename": "golden",
    }
    txn = {
        "date": "2025-01-01",
        "description": "Txn",
        "amount": -15000.13,
        "reference": None,
        "row_number": 4,
        "extra": 1,
    }
    matches = [
        {"bank_txn": txn, "ledger_txn": txn, "match_type": "matched", "match_confidence": 1, "ledger_txns": []},
        {
            "bank_txn": txn,
            "ledger_txn": None,
            "match_type": "bank_only",
            "match_confidence": 0,
            "ledger_txns": [],
            "split_search_limited": True,
        },
        {
            "bank_txn": None,
            "ledger_txn": None,
            "match_type": "matched",
            "match_confidence": 0.9,
            "ledger_txns": [txn, txn],
        },
    ]
    rec_tests = [
        {
            "test_name": "Same-day transfers",
            "test_key": "interbank_transfers",
            "flagged_count": 1,
            "severity": "high",
            "flagged_items": [
                {"description": "x", "details": {"source": "bank", "row_number": 4, "partner_count": 1, "other": 2}}
            ],
            "pair_groups": [{"group_id": "T1", "members": [{"source": "bank", "row_number": 4, "side": "debit"}]}],
        },
        {"test_name": "Stale", "test_key": "stale", "flagged_count": 0, "severity": "low", "flagged_items": []},
    ]
    summary = {"matched_count": 1, "bank_only_count": 1, "total_bank": 5}
    bank = {
        "summary": {**summary, "matches": matches},
        "rec_tests": rec_tests,
        "composite_score": None,
        "filename": "golden",
    }

    candidates = [
        ("/export/je-testing-memo", _testing_body(je_a, je_b)),
        ("/export/csv/je-testing", _testing_body(je_a, je_b)),
        ("/export/ap-testing-memo", _testing_body(ap_a, ap_b)),
        ("/export/csv/ap-testing", _testing_body(ap_a, None)),  # type: ignore[arg-type]
        ("/export/three-way-match-memo", twm),
        ("/export/csv/three-way-match", twm),
        ("/export/bank-rec-memo", {**bank, "summary": summary}),
        ("/export/csv/bank-rec", {**bank, "matches": matches}),
    ]
    specs = build_export_specs()
    return [{"route": route, "body": body} for route, body in candidates if route in specs]


def render() -> tuple[str, str]:
    from shared.export_compact import (
        COMPACT_MARKER,
        COMPACT_VERSION,
        POOLS_KEY,
        build_export_specs,
        compact_request,
    )

    specs = build_export_specs()
    ts = (
        "/**\n"
        " * GENERATED by scripts/generate_export_specs_ts.py from backend/shared/export_compact.py.\n"
        " * Do not edit by hand. Sprint 1010: each export request carries only the fields its\n"
        " * generator reads (see that module for the grammar).\n"
        " */\n"
        "export type ExportSpecNode =\n"
        "  | true\n"
        "  | {\n"
        "      fields?: Record<string, ExportSpecNode>\n"
        "      rows?: Record<string, ExportSpecNode>\n"
        "      list?: ExportSpecNode\n"
        "      other?: boolean\n"
        "      limit?: number\n"
        "      drop?: string[]\n"
        "      pool?: string\n"
        "    }\n\n"
        f"export const COMPACT_MARKER = {json.dumps(COMPACT_MARKER)}\n"
        f"export const POOLS_KEY = {json.dumps(POOLS_KEY)}\n"
        f"export const COMPACT_VERSION = {COMPACT_VERSION}\n\n"
        "/** Each export route's spec. A route that is not listed is sent as it is. */\n"
        f"export const EXPORT_SPECS: Readonly<Record<string, ExportSpecNode>> = {json.dumps(specs, indent=2)}\n"
    )
    cases = [{**c, "compact": compact_request(c["body"], specs[c["route"]])} for c in _cases()]
    golden = json.dumps(cases, indent=1, ensure_ascii=False) + "\n"
    return ts, golden


def main() -> int:
    ts, golden = render()
    if "--check" in sys.argv:
        stale = [
            p
            for p, text in ((SPECS_TS, ts), (GOLDEN, golden))
            if not p.exists() or p.read_text(encoding="utf-8") != text
        ]
        for p in stale:
            print(f"{p.relative_to(REPO)} is out of date; run python scripts/generate_export_specs_ts.py")
        return 1 if stale else 0
    SPECS_TS.write_text(ts, encoding="utf-8", newline="\n")
    GOLDEN.write_text(golden, encoding="utf-8", newline="\n")
    print(f"wrote {SPECS_TS.relative_to(REPO)} and {GOLDEN.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
