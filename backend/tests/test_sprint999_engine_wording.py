"""Sprint 999 (pre-launch prompt 8, review CHG-35 / CHG-37 / CHG-08): published
descriptions say what the engines do at their boundaries. The engines don't change.

8A  Round amounts. The engines skip only amounts *below* the minimum
    (``if amt < config.round_amount_threshold: continue``), so the minimum itself
    is in scope; the settings said "Only flag amounts above this". The list keeps
    the most severe first and the largest within each severity
    (``keep_most_severe``); the methodology said "the 50 largest".

8B  Risk-tier bands. ``score_to_risk_tier`` uses upper bounds (<= 10, <= 25,
    <= 50). The legend said "0-10 | 11-25 | 26-50 | 51-100", and scores print to
    one decimal, so 10.5, 25.5 and 50.5 were in no published band. The bands
    are now defined once (``RISK_TIER_BANDS``) and the lookup, the memo legend,
    the methodology text and the guides all read that definition.

8C  Bank transfer pairs. Each side must be at or above $10,000 and the two
    amounts agree within $1.00. The memo and follow-up said "pairs above
    $10,000", so a $10,000.00 pair was flagged while the memo said it was out
    of scope. The threshold, the inclusive comparison and the tolerance are in
    the bank configuration and the applied-thresholds object, and the memo, the
    follow-up and the CSV read them from the run.
"""

from __future__ import annotations

import csv
import io
import re
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from bank_reconciliation import (
    DEFAULT_INTERBANK_PAIR_TOLERANCE,
    DEFAULT_INTERBANK_TRANSFER_THRESHOLD,
    BankRecConfig,
    BankTransaction,
    MatchType,
    ReconciliationMatch,
    _test_interbank_transfers,
    describe_interbank_scope,
    interbank_thresholds_applied,
)
from shared.export_schemas import BankRecThresholdsInput
from shared.follow_up_procedures import PROCEDURES, get_follow_up_procedure
from shared.memo_base import RISK_SCALE_LEGEND, format_risk_tier_label
from shared.round_amounts import ROUND_AMOUNT_PATTERNS_4TIER, detect_round_amount, keep_most_severe
from shared.testing_enums import (
    RISK_TIER_BANDS,
    RiskTier,
    Severity,
    risk_tier_band_ranges,
    score_to_risk_tier,
)

REPO = Path(__file__).resolve().parents[2]
FRONTEND = REPO / "frontend" / "src"
METHODOLOGY = FRONTEND / "content" / "methodology-sources.ts"
GUIDES = FRONTEND / "content" / "tool-guides"
SETTINGS_FIELDS = FRONTEND / "components" / "settings" / "testingConfigFields.ts"
ENGINES = REPO / "backend" / "services" / "audit"

TIER_GUIDES = (
    "ap-testing",
    "ar-aging",
    "bank-rec",
    "fixed-assets",
    "inventory-testing",
    "journal-entry-testing",
    "payroll-testing",
    "revenue-testing",
)

SELECTION_RULE = "when more than 50 qualify, the 50 listed are the most severe, largest first within each severity"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


# ─────────────────────────── 8A: round amounts ───────────────────────────


class TestRoundAmounts:
    @pytest.mark.parametrize(
        "engine", ["je_testing", "ap_testing", "payroll_testing", "revenue_testing"], ids=lambda e: e
    )
    def test_each_engine_skips_only_amounts_below_the_minimum(self, engine):
        """The minimum is inclusive in all four engines, and each lists at most 50."""
        source = _text(ENGINES / engine / "analysis.py")
        assert re.search(r"if (?:float\()?\w+\)? < config\.round_amount_threshold:", source), engine
        assert not re.search(r"<= config\.round_amount_threshold", source), engine
        assert re.search(r"round_amount_max_flags: int = 50\b", source), engine

    def test_an_amount_equal_to_the_minimum_is_in_scope(self):
        assert detect_round_amount(10_000.0, threshold=10_000.0) is not None
        assert detect_round_amount(10_000.0, threshold=10_000.01) is None

    def test_settings_say_at_or_above(self):
        text = _text(SETTINGS_FIELDS)
        rows = [line for line in text.splitlines() if "key: 'round_amount_threshold'" in line]
        assert len(rows) == 3
        for row in rows:
            assert "at or above this" in row, row
        assert "amounts above this" not in text

    def test_methodology_describes_the_selection_rule_not_the_50_largest(self):
        text = _text(METHODOLOGY)
        for test in (
            "T4 Round Dollar Amounts",
            "AP-T4 Round Dollar Amounts",
            "PR-T3 Round Salary Amounts",
            "RT-03 Round Amount Revenue Entries",
        ):
            block = text[text.index(f"test: '{test}'") :]
            rule = block[: block.index("kind:")]
            assert SELECTION_RULE in rule, test
            assert "50 largest" not in rule, test
            assert "$10,000 or more" in rule, test  # the published minimum is already inclusive

    def test_the_published_order_is_the_selector_order(self):
        """A large LOW never displaces a HIGH; within a severity the larger comes first."""
        flags = [(Severity.LOW, Decimal(9_000_000))] + [(Severity.HIGH, Decimal(100_000 + i)) for i in range(60)]
        kept, total = keep_most_severe(list(flags), severity_of=lambda f: f[0], amount_of=lambda f: f[1], cap=50)
        assert total == 61
        assert all(sev is Severity.HIGH for sev, _ in kept)
        assert [amt for _, amt in kept] == sorted((amt for _, amt in kept), reverse=True)
        assert ROUND_AMOUNT_PATTERNS_4TIER[-1][0] == 10_000.0


# ─────────────────────────── 8B: risk-tier bands ───────────────────────────

_LEGEND_BAND = re.compile(r"(Low|Moderate|Elevated|High): (?:0 through (\d+)|above (\d+) through (\d+))")


def _legend_bands(legend: str) -> list[tuple[str, float, bool, float]]:
    """(label, lower, lower_inclusive, upper) read back from the printed legend."""
    bands = []
    for m in _LEGEND_BAND.finditer(legend):
        if m.group(2) is not None:
            bands.append((m.group(1), 0.0, True, float(m.group(2))))
        else:
            bands.append((m.group(1), float(m.group(3)), False, float(m.group(4))))
    return bands


def _legend_label_for(score: float, legend: str) -> str:
    matches = [
        label
        for label, lower, inclusive, upper in _legend_bands(legend)
        if (score >= lower if inclusive else score > lower) and score <= upper
    ]
    assert len(matches) == 1, (score, matches)
    return matches[0]


SCORES = [
    (0, RiskTier.LOW),
    (9.9, RiskTier.LOW),
    (10, RiskTier.LOW),
    (10.04, RiskTier.MODERATE),
    (10.5, RiskTier.MODERATE),
    (11, RiskTier.MODERATE),
    (25, RiskTier.MODERATE),
    (25.5, RiskTier.ELEVATED),
    (26, RiskTier.ELEVATED),
    (50, RiskTier.ELEVATED),
    (50.5, RiskTier.HIGH),
    (51, RiskTier.HIGH),
    (100, RiskTier.HIGH),
]


class TestRiskTierBands:
    @pytest.mark.parametrize("score,tier", SCORES, ids=[str(s) for s, _ in SCORES])
    def test_tier_and_printed_legend_agree(self, score, tier):
        assert score_to_risk_tier(score) is tier
        assert _legend_label_for(score, RISK_SCALE_LEGEND).lower() == tier.value
        label, _ = format_risk_tier_label({"risk_tier": tier.value, "score": score})
        assert label.startswith(tier.value.upper())

    def test_legend_wording(self):
        assert (
            "Diagnostic Score Scale: Low: 0 through 10  |  Moderate: above 10 through 25  |  "
            "Elevated: above 25 through 50  |  High: above 50 through 100"
        ) in RISK_SCALE_LEGEND
        assert "11\u201325" not in RISK_SCALE_LEGEND

    def test_every_tenth_on_the_scale_is_in_exactly_one_band(self):
        for tenths in range(0, 1001):
            score = tenths / 10
            assert _legend_label_for(score, RISK_SCALE_LEGEND).lower() == score_to_risk_tier(score).value

    def test_band_definition_is_contiguous(self):
        uppers = [u for u, _, _ in RISK_TIER_BANDS]
        assert uppers == sorted(uppers) and uppers[-1] == 100
        assert [t for _, t, _ in RISK_TIER_BANDS] == [
            RiskTier.LOW,
            RiskTier.MODERATE,
            RiskTier.ELEVATED,
            RiskTier.HIGH,
        ]
        assert [span for _, _, span in risk_tier_band_ranges()] == [
            "0 through 10",
            "above 10 through 25",
            "above 25 through 50",
            "above 50 through 100",
        ]

    def test_other_backend_tier_functions_use_the_shared_bands(self):
        from engagement_dashboard_engine import _compute_overall_tier
        from shared.tb_diagnostic_constants import get_diagnostic_tier

        for tenths in range(0, 1001, 5):
            score = tenths / 10
            expected = score_to_risk_tier(score).value
            assert get_diagnostic_tier(score) == expected, score
            assert _compute_overall_tier(score) == expected, score

    def test_bank_rec_score_tier_uses_the_shared_bands(self):
        from bank_reconciliation import ReconciliationSummary, RecTestResult, compute_bank_rec_diagnostic_score

        def score_for(*names: str) -> dict:
            tests = [RecTestResult(test_name=n, flagged_count=1, severity="high") for n in names]
            return compute_bank_rec_diagnostic_score(tests, ReconciliationSummary())

        ten = score_for("Stale Deposits (>10 days)", "Stale Checks (>90 days)")  # 6 + 4
        assert ten["score"] == 10 and ten["risk_tier"] == "low"
        fifteen = score_for("Interbank Transfers")
        assert fifteen["score"] == 15 and fifteen["risk_tier"] == "moderate"

    def test_generated_frontend_module_is_current(self):
        out = subprocess.run(
            [sys.executable, str(REPO / "scripts" / "generate_engine_wording_ts.py"), "--check"],
            capture_output=True,
            text=True,
        )
        assert out.returncode == 0, out.stdout + out.stderr

    def test_methodology_reads_the_generated_scale(self):
        text = _text(METHODOLOGY)
        assert "import { INTERBANK_TRANSFER, RISK_TIER_SCALE_TEXT } from './engine-wording.generated'" in text
        assert text.count("${RISK_TIER_SCALE_TEXT}") == 8
        for stale in ("0-10 Low", "11-25 Moderate", "26-50 Elevated", "51-100 High"):
            assert stale not in text

    @pytest.mark.parametrize("guide", TIER_GUIDES)
    def test_guides_read_the_generated_bands(self, guide):
        text = _text(GUIDES / f"{guide}.ts")
        assert "bands: riskTierBands({" in text, guide
        for stale in ("'0–10'", "'11–25'", "'26–50'", "'51–100'"):
            assert stale not in text, (guide, stale)


# ─────────────────────────── 8C: bank transfer pairs ───────────────────────────


def _pair(amount_out: str, amount_in: str, day: str = "2026-03-31") -> list[ReconciliationMatch]:
    return [
        ReconciliationMatch(
            bank_txn=BankTransaction(date=day, description="Transfer out", amount=Decimal(amount_out)),
            match_type=MatchType.BANK_ONLY,
        ),
        ReconciliationMatch(
            bank_txn=BankTransaction(date=day, description="Transfer in", amount=Decimal(amount_in)),
            match_type=MatchType.BANK_ONLY,
        ),
    ]


class TestInterbankEngine:
    @pytest.mark.parametrize(
        "out,inn,flagged",
        [
            ("-10000.00", "10000.00", 1),  # exactly at the threshold: in scope
            ("-9999.99", "9999.99", 0),  # one cent below
            ("-10000.01", "10000.01", 1),  # one cent above
            ("-10000.00", "9999.99", 0),  # one side below: out of scope, though within $1.00
            ("-10000.00", "10001.00", 1),  # amounts agree within $1.00
            ("-10000.00", "10001.01", 0),  # more than $1.00 apart
        ],
    )
    def test_threshold_is_inclusive_on_both_sides(self, out, inn, flagged):
        assert _test_interbank_transfers(_pair(out, inn)).flagged_count == flagged

    def test_defaults_live_in_the_bank_configuration(self):
        config = BankRecConfig()
        assert config.interbank_transfer_threshold == DEFAULT_INTERBANK_TRANSFER_THRESHOLD == Decimal("10000.00")
        assert config.interbank_pair_tolerance == DEFAULT_INTERBANK_PAIR_TOLERANCE == Decimal("1.00")
        with pytest.raises(ValueError):
            BankRecConfig(interbank_transfer_threshold=Decimal("-1"))

    def test_scope_wording(self):
        assert describe_interbank_scope() == "at or above $10,000, with the two amounts agreeing within $1.00"
        assert interbank_thresholds_applied(None) == (Decimal("10000.00"), Decimal("1.00"))
        assert interbank_thresholds_applied(
            {"interbank_transfer_threshold": "12500.00", "interbank_pair_tolerance": "0.50"}
        ) == (Decimal("12500.00"), Decimal("0.50"))

    def test_applied_thresholds_schema_carries_both(self):
        model = BankRecThresholdsInput(
            materiality="50000",
            performance_materiality="50000",
            interbank_transfer_threshold="10000.00",
            interbank_pair_tolerance="1.00",
            materiality_source="default",
        )
        assert model.interbank_transfer_threshold == Decimal("10000.00")
        assert model.interbank_pair_tolerance == Decimal("1.00")


class TestInterbankFollowUp:
    def test_follow_up_fills_the_run_values(self):
        text = get_follow_up_procedure(
            "bank_reconciliation",
            "interbank_transfers",
            values={"interbank_scope": describe_interbank_scope()},
        )
        assert "pairs with each side at or above $10,000, with the two amounts agreeing within $1.00," in text
        assert "above $10,000 as" not in text

    def test_follow_up_never_prints_the_placeholder(self):
        with pytest.raises(KeyError):
            get_follow_up_procedure("bank_reconciliation", "interbank_transfers")

    def test_only_these_follow_ups_have_a_placeholder(self):
        with_braces = [
            (tool, key)
            for tool, tests in PROCEDURES.items()
            for key, variants in tests.items()
            if any("{" in v for v in variants)
        ]
        assert with_braces == [
            ("fixed_asset_testing", "residual_value_anomalies"),  # Sprint 1113
            ("bank_reconciliation", "interbank_transfers"),
        ]


# Statement closes 2026-03-31: one transfer pair of exactly $10,000.00.
BANK_CSV = (
    "Date,Description,Amount\n"
    "2026-03-01,Opening deposit,5000.00\n"
    "2026-03-31,Transfer to savings,-10000.00\n"
    "2026-03-31,Transfer from operating,10000.00\n"
).encode()
LEDGER_CSV = b"Date,Description,Amount\n2026-03-01,Opening deposit,5000.00\n"


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    return " ".join(" ".join((p.extract_text() or "") for p in reader.pages).split())


async def _post(path: str, **kwargs) -> httpx.Response:
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        return await client.post(path, **kwargs)


async def _reconcile() -> dict:
    response = await _post(
        "/audit/bank-reconciliation",
        files={
            "bank_file": ("bank.csv", BANK_CSV, "text/csv"),
            "ledger_file": ("ledger.csv", LEDGER_CSV, "text/csv"),
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def _memo_body(screen: dict) -> dict:
    body = {k: v for k, v in screen.items() if k != "summary"}
    body["summary"] = {k: v for k, v in screen["summary"].items() if k != "matches"}
    body["filename"] = "bank"
    return body


def _csv_section(data: bytes, title: str) -> dict[str, list[str]]:
    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
    start = rows.index([title]) + 2
    out: dict[str, list[str]] = {}
    for row in rows[start:]:
        if not row:
            break
        out[row[0]] = row[1:]
    return out


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
class TestInterbankThroughTheRoutes:
    async def test_run_flags_the_10000_pair_and_discloses_the_thresholds(self):
        screen = await _reconcile()
        counts = {t["test_name"]: t["flagged_count"] for t in screen["rec_tests"]}
        assert counts["Interbank Transfers"] == 1
        thresholds = screen["active_thresholds"]
        assert thresholds["interbank_transfer_threshold"] == "10000.00"
        assert thresholds["interbank_pair_tolerance"] == "1.00"

    async def test_memo_says_at_or_above_in_thresholds_and_follow_up(self):
        screen = await _reconcile()
        response = await _post("/export/bank-rec-memo", json=_memo_body(screen))
        assert response.status_code == 200, response.text
        text = _pdf_text(response.content)
        assert re.search(r"Same-day transfer pairs\s*\.*\s*each side at or above \$10,000\.00 — Paciolus default", text)
        assert re.search(r"Transfer pairing tolerance\s*\.*\s*\$1\.00 — Paciolus default", text)
        assert (
            "investigating same-day matching debit/credit pairs with each side at or above $10,000, "
            "with the two amounts agreeing within $1.00, as potential check kiting indicators"
        ) in text
        assert "pairs above $10,000" not in text
        assert "{interbank_scope}" not in text
        assert "Diagnostic Score Scale: Low: 0 through 10 | Moderate: above 10 through 25" in text

    async def test_methodology_table_reads_the_run_values(self):
        """The live route sends no ``test_results`` (the memo prints a one-line methodology);
        the sample-report generator does, and then the table row reads the run's thresholds."""
        from bank_reconciliation_memo_generator import generate_bank_rec_memo

        screen = await _reconcile()
        body = _memo_body(screen)
        # As the export route passes it: the thresholds through the export model (Decimals).
        body["active_thresholds"] = BankRecThresholdsInput(**body["active_thresholds"]).model_dump()
        body["test_results"] = [
            {"test_name": "Interbank Transfers", "test_key": "interbank_transfers", "test_tier": "advanced"}
        ]
        text = _pdf_text(generate_bank_rec_memo(body))
        assert (
            "Flags same-day matching debit/credit pairs with each side at or above $10,000, with the two "
            "amounts agreeing within $1.00 (Paciolus defaults), as potential check-kiting indicators"
        ) in text
        assert "above $10,000 (a Paciolus default)" not in text

    async def test_memo_uses_the_run_values_not_a_copy(self):
        screen = await _reconcile()
        body = _memo_body(screen)
        body["active_thresholds"]["interbank_transfer_threshold"] = "12500.00"
        body["active_thresholds"]["interbank_pair_tolerance"] = "0.50"
        text = _pdf_text((await _post("/export/bank-rec-memo", json=body)).content)
        assert "each side at or above $12,500, with the two amounts agreeing within $0.50" in text
        assert re.search(r"each side at or above \$12,500\.00 — Paciolus default", text)

    async def test_older_export_without_the_keys_prints_the_engine_defaults(self):
        screen = await _reconcile()
        body = _memo_body(screen)
        del body["active_thresholds"]["interbank_transfer_threshold"]
        del body["active_thresholds"]["interbank_pair_tolerance"]
        text = _pdf_text((await _post("/export/bank-rec-memo", json=body)).content)
        assert "each side at or above $10,000, with the two amounts agreeing within $1.00" in text

    async def test_csv_lists_the_threshold_and_tolerance(self):
        screen = await _reconcile()
        response = await _post(
            "/export/csv/bank-rec", json={**screen, "matches": screen["summary"]["matches"], "filename": "bank"}
        )
        assert response.status_code == 200, response.text
        thresholds = _csv_section(response.content, "THRESHOLDS APPLIED")
        assert thresholds["Same-day transfer pairs: each side at or above"] == ["10000.00", "Paciolus default"]
        assert thresholds["Same-day transfer pairs: pairing tolerance"] == ["1.00", "Paciolus default"]
