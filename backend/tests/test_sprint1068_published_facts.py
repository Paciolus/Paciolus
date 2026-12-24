"""Sprint 1068 (pre-launch order 26, 16C): other published facts the code contradicted.

- Seats: there is no "Manage Seats" control. Settings > Billing shows a firm plan's
  seats with "Contact us to add seats" (add-seats is refused for the sales-only tiers,
  routes/billing.py add_seats_endpoint) and "Remove Seat"; members are invited from
  Settings > Team.
- History: the history page reads GET /activity/history from the account; nothing is
  kept in the browser, so the footer no longer says it is.
"""

from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
USER_GUIDE = (REPO / "docs/07-user-facing/USER_GUIDE.md").read_text(encoding="utf-8")
BILLING_PAGE = (REPO / "frontend/src/app/settings/billing/page.tsx").read_text(encoding="utf-8")
TIMELINE = (REPO / "frontend/src/components/history/HeritageTimeline.tsx").read_text(encoding="utf-8")
HISTORY_HOOK = (REPO / "frontend/src/hooks/useActivityHistory.ts").read_text(encoding="utf-8")


def test_guide_names_the_seat_controls_the_billing_page_has():
    assert "Manage Seats" not in USER_GUIDE
    assert "Manage Seats" not in BILLING_PAGE
    assert "{SALES_CONTACT_LABEL} to add seats" in BILLING_PAGE
    assert "Remove Seat" in BILLING_PAGE
    assert "**Contact us to add seats**" in USER_GUIDE
    assert "**Remove Seat**" in USER_GUIDE
    assert (REPO / "frontend/src/app/settings/team/page.tsx").exists()
    assert USER_GUIDE.count("Settings > Team") >= 2


def test_add_seats_is_refused_for_sales_only_tiers():
    from billing.price_config import SALES_ONLY_TIERS, SELF_SERVE_TEAM_TIERS_ENABLED, is_self_serve_purchasable

    assert not SELF_SERVE_TEAM_TIERS_ENABLED
    assert all(not is_self_serve_purchasable(t) for t in SALES_ONLY_TIERS)


def test_history_footer_does_not_say_history_is_in_the_browser():
    assert "stored locally on your device" not in TIMELINE
    assert "History is saved to your account" in TIMELINE
    assert "/activity/history" in HISTORY_HOOK
    assert "localStorage" not in HISTORY_HOOK and "sessionStorage" not in HISTORY_HOOK
