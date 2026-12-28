"""Sprint 887 / 12J-12K (review OUT-31, OUT-32): authoritative references carry the right titles and periods."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

import standards_registry

BACKEND = Path(__file__).resolve().parent.parent
LANG = BACKEND / "shared" / "authoritative_language"


def _refs(file: str, domain: str) -> list[dict]:
    data = yaml.safe_load((LANG / file).read_text(encoding="utf-8"))
    tools = data.get("tools", data)
    return tools[domain]["references"]


def _paragraphs(spec: str) -> set[int]:
    """'25-1 through 25-5, 25-13' -> {1, 2, 3, 4, 5, 13} (the paragraph numbers after the section)."""
    out: set[int] = set()
    for part in spec.split(","):
        m = re.search(r"\d+-(\d+)(?:\s+through\s+\d+-(\d+))?", part)
        if m:
            lo = int(m.group(1))
            out.update(range(lo, int(m.group(2) or lo) + 1))
    return out


class TestRevenueReferences:
    """12J: ASC 606-10-32 is Measurement (contract costs are ASC 340-40)."""

    def test_606_10_32_is_measurement(self):
        ref = next(r for r in _refs("fasb_scope_methodology.yml", "revenue_testing") if r["code"] == "ASC 606-10-32")
        assert standards_registry.get(ref["code"]).title == "Revenue from Contracts with Customers — Measurement"

    def test_every_paragraph_the_revenue_procedures_cite_is_listed(self):
        cited: set[tuple[str, int]] = set()
        for path in [
            BACKEND / "services" / "audit" / "revenue_testing" / "analysis.py",
            BACKEND / "revenue_testing_memo_generator.py",
            BACKEND / "shared" / "follow_up_procedures.py",
        ]:
            for section, para in re.findall(r"ASC 606-10-(\d+)-(\d+)", path.read_text(encoding="utf-8")):
                cited.add((section, int(para)))
        assert cited, "the revenue procedures cite ASC 606 paragraphs"
        listed = {
            r["code"].rsplit("-", 1)[1]: _paragraphs(r["paragraph"])
            for r in _refs("fasb_scope_methodology.yml", "revenue_testing")
            if r["code"].startswith("ASC 606-10-")
        }
        missing = sorted(f"606-10-{s}-{p}" for s, p in cited if p not in listed.get(s, set()))
        assert not missing, missing


class TestCompensatedAbsences:
    """12K: GASB Statement 101 replaced Statement 16; order 45 (R3) cites only the current one."""

    def test_only_statement_101_is_cited(self):
        codes = [r["code"] for r in _refs("gasb_scope_methodology.yml", "payroll_testing")]
        assert codes == ["GASB Statement No. 101"]
        standard = standards_registry.get("GASB Statement No. 101")
        assert standard.title == "Compensated Absences"
        assert "fiscal years beginning after 15 December 2023" in standard.revision_note

    def test_gasb_payroll_memo_prints_101_with_its_period(self):
        import io

        from pypdf import PdfReader

        from payroll_testing_memo_generator import generate_payroll_testing_memo
        from shared.framework_resolution import ResolvedFramework

        pdf = generate_payroll_testing_memo(
            {"composite_score": {"score": 0.0, "risk_tier": "low"}, "test_results": [], "data_quality": {}},
            filename="p",
            resolved_framework=ResolvedFramework.GASB,
        )
        text = " ".join(" ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(pdf)).pages).split())
        assert "Statement No. 101" in text and "Statement No. 16" not in text
        assert "fiscal years beginning after 15 December 2023" in text
