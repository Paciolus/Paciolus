"""Sprint 842: the numbers in pricing and marketing copy come from the code.

The claims review found copy that had drifted from what the product does:
"no credit card required" (checkout collects one), "140+ automated tests"
(the registry sums to 97), a 50 MB file limit (it is 100 MB), "$80/$70 per
seat, 8-22" (it is $65 up to 20 / $45 up to 100), Professional "unlimited
uploads" (it is 500), "next business day" / "8 hr" / "custom SLA" support
promises nobody staffs. These tests tie each figure to its source.
"""

import re
from pathlib import Path

import tools_registry
from billing.price_config import (
    ENTERPRISE_SEAT_PRICE,
    PROFESSIONAL_SEAT_PRICE,
    SELF_SERVE_TEAM_TIERS_ENABLED,
    TRIAL_PERIOD_DAYS,
)
from shared.row_limits import published_limits_summary
from shared.upload_pipeline import MAX_FILE_SIZE_MB

REPO = Path(__file__).resolve().parents[2]
PRICING_TS = (REPO / "frontend/src/domain/pricing.ts").read_text(encoding="utf-8")
LEDGER_TS = (REPO / "frontend/src/content/tool-ledger.ts").read_text(encoding="utf-8")
USER_GUIDE = (REPO / "docs/07-user-facing/USER_GUIDE.md").read_text(encoding="utf-8")


def _ts_number(source: str, name: str) -> int:
    match = re.search(rf"export const {name} = (\d+)", source)
    assert match, f"{name} not found"
    return int(match.group(1))


def test_trial_length_matches_backend():
    assert _ts_number(PRICING_TS, "TRIAL_DAYS") == TRIAL_PERIOD_DAYS


def test_self_serve_team_tier_flag_matches_backend():
    """Sprint 858: the pricing page's "Contact us" switch mirrors the checkout gate."""
    match = re.search(r"export const SELF_SERVE_TEAM_TIERS_ENABLED = (true|false)", PRICING_TS)
    assert match, "SELF_SERVE_TEAM_TIERS_ENABLED not found"
    assert (match.group(1) == "true") is SELF_SERVE_TEAM_TIERS_ENABLED


def test_ledger_test_counts_match_the_registry():
    """Order 23: the ledger reads every test count from the registry (generated catalog)."""
    assert not re.findall(r"testCount: (\d+|null)", LEDGER_TS), "tool-ledger.ts types a test count"
    derived = re.findall(r"testCount: registryTestCount\('([^']+)'\)", LEDGER_TS)
    assert sorted(derived) == sorted(t.slug for t in tools_registry.marketing_audit_tools())


def test_marketing_test_count_is_derived_not_typed():
    for rel in (
        # Sprint 951: the home page's ledger-testing card shows the total too.
        "frontend/src/app/(marketing)/page.tsx",
        "frontend/src/components/marketing/stage/ProofBand.tsx",
    ):
        source = (REPO / rel).read_text(encoding="utf-8")
        assert "TOTAL_AUTOMATED_TESTS" in source, rel
        assert "140" not in source, rel


def test_monthly_upload_limits_are_derived_from_the_plan_file():
    """Sprint 891 (16B): the row reads the plan file both sides load, so it cannot drift.

    (Before, this test parsed the literal numbers; frontend/src/__tests__/Sprint891PlanFile.test.ts
    now pins the values the page shows.)
    """
    row = re.search(r"feature: 'Monthly uploads',(.*?)\}", PRICING_TS).group(1)
    for tier in ("free", "solo", "professional", "enterprise"):
        assert f"uploadsPerMonth('{tier}')" in row, tier
    assert re.search(r"'\d+'", row) is None, "a literal limit is back in the Monthly uploads row"


def test_seat_configs_are_derived_from_the_plan_file():
    block = PRICING_TS[PRICING_TS.index("export const SEAT_CONFIGS") :]
    block = block[: block.index("}))") + 3]
    assert "PLANS.seat_price_cents" in block and "max_team_seats" in block
    assert not re.search(r"(seatMonthly|maxSeats|baseSeats):\s*\d", block), "a literal seat figure is back"


def test_file_limits_in_copy_match_the_upload_pipeline():
    # Pre-launch order 20: the pricing FAQ is written from the upload capabilities
    # (uploadLimitsSummary); the user guide carries the same sentence between markers.
    assert "uploadLimitsSummary(DEFAULT_UPLOAD_CAPABILITIES)" in PRICING_TS
    block = re.search(r"<!-- row-limits:start -->(.*?)<!-- row-limits:end -->", USER_GUIDE)
    assert block, "the user guide's row-limits block is missing"
    assert block.group(1) == published_limits_summary(MAX_FILE_SIZE_MB), (
        "docs/07-user-facing/USER_GUIDE.md §2.2 drifted from shared/row_limits.py; "
        "write published_limits_summary() between the markers"
    )
    assert "50 MB" not in USER_GUIDE


def test_user_guide_seat_prices_match_price_config():
    assert f"${PROFESSIONAL_SEAT_PRICE['monthly'] // 100}/month" in USER_GUIDE
    assert f"${ENTERPRISE_SEAT_PRICE['monthly'] // 100}/month" in USER_GUIDE


RETIRED_BILLING_CLAIMS = (
    "no credit card required",
    "most popular",
    "dedicated account manager",
    "custom sla",
    "8 hr response",
    "next business day",
    "no hard row limit",
    "start of each calendar month",
    "can also be invoiced",
)


def test_retired_billing_claims_stay_retired():
    hits = []
    for rel in (
        "frontend/src/domain/pricing.ts",
        "frontend/src/app/(marketing)/pricing/page.tsx",
        "frontend/src/app/(marketing)/page.tsx",
        "docs/07-user-facing/USER_GUIDE.md",
    ):
        text = (REPO / rel).read_text(encoding="utf-8").lower()
        hits += [f"{rel}: {p!r}" for p in RETIRED_BILLING_CLAIMS if p in text]
    assert not hits, hits


def _guide_section(heading: str) -> str:
    start = USER_GUIDE.index(heading)
    end = USER_GUIDE.find("\n#", start + len(heading))
    return USER_GUIDE[start : end if end > 0 else None]


# Pre-launch order 26 (16A, decision 8): the app offers cancellation (Solo stays on to
# the end of the paid period, then Free) and no scheduled downgrade; the one plan change
# the backend makes (/billing/change-plan) is immediate and prorated, and nothing calls it.
RETIRED_PLAN_CHANGE_CLAIMS = (
    "at the end of the billing period for downgrades",
    "upgrade or downgrade at any time",
    "upgrade/downgrade",
    '"manage billing"',
)


def test_user_guide_describes_plan_changes_the_product_makes():
    text = USER_GUIDE.lower()
    hits = [p for p in RETIRED_PLAN_CHANGE_CLAIMS if p in text]
    assert not hits, hits
    plan = _guide_section("### 21.4")
    assert 'To move from Solo to Free, click **"Cancel Subscription"**' in plan
    assert "until the end of the period you have paid for, then your account moves to Free" in plan
    assert '**"Manage Payment Details"**' in plan
    faq = USER_GUIDE[USER_GUIDE.index("**Q: Can I change my plan?**") :]
    faq = faq[: faq.index("\n\n")]
    assert "To move from Solo to Free, cancel in Settings > Billing" in faq
    assert "end of the billing period" not in faq


def test_settings_billing_card_offers_no_downgrade():
    page = (REPO / "frontend/src/app/settings/page.tsx").read_text(encoding="utf-8")
    assert "Upgrade or downgrade" not in page
    assert "Upgrade or cancel" in page


def test_standard_setter_count_matches_the_registry():
    """The proof band shows the number of standard-setters cited (Sprint 843; Sprint 950).

    Sprint 950: the count is derived on the frontend — `STANDARD_SETTERS` in
    `content/authorities.ts` collects the authorities flagged `standardSetter`,
    and the proof band shows `STANDARD_SETTERS.length`. This ties that set to
    the bodies in the standards registry.
    """
    import standards_registry

    setter = {
        "ISA": "IAASB",
        "PCAOB": "PCAOB",
        "AICPA": "AICPA",
        "ASC": "FASB",
        "IFRS": "IASB",
        "IAS": "IASB",
        "IRS": "IRS",
    }
    bodies = {setter[s.body] for s in standards_registry.STANDARDS if s.body in setter}
    authorities = (REPO / "frontend/src/content/authorities.ts").read_text(encoding="utf-8")
    flagged = set(re.findall(r"standardSetter: '([A-Z]+)'", authorities))
    assert flagged == bodies

    proof = (REPO / "frontend/src/components/marketing/stage/ProofBand.tsx").read_text(encoding="utf-8")
    assert "STANDARD_SETTERS.length" in proof
    assert "STANDARD_SETTERS.join(" in proof


def test_user_guide_history_passage_names_both_ways_to_delete():
    """Pre-launch order 26 (16B): no app control clears history (DELETE /activity/clear
    has no caller), and self-service deletion exists at Settings > Profile > Your Data."""
    assert "Clear All Activity History" not in USER_GUIDE
    passage = USER_GUIDE[USER_GUIDE.index("**Keeping and deleting history:**") :]
    passage = passage[: passage.index("\n\n")]
    assert "Settings > Profile > Your Data" in passage
    assert "privacy@paciolus.com" in passage
    frontend = REPO / "frontend/src"
    callers = [
        p for p in frontend.rglob("*.ts*") if "__tests__" not in p.parts and "/activity/clear" in p.read_text("utf-8")
    ]
    assert not callers, f"an app control now clears history; update the guide: {callers}"
