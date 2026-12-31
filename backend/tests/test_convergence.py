"""
Tests for the Cross-Tool Account Convergence Index.

Covers:
- Account extractors (per-tool)
- Convergence aggregation logic
- ToolRun flagged_accounts column storage
- Route registration
"""

import json

import pytest

from shared.account_extractors import (
    ACCOUNT_EXTRACTORS,
    extract_ap_accounts,
    extract_ar_aging_accounts,
    extract_flux_accounts,
    extract_je_accounts,
    extract_multi_period_accounts,
    extract_revenue_accounts,
    extract_tb_accounts,
)
from tests.helpers.route_inventory import all_routes

# ---------------------------------------------------------------------------
# TestAccountExtractors
# ---------------------------------------------------------------------------


class TestExtractTbAccounts:
    """Extract from TB Diagnostics abnormal_balances."""

    def test_empty_result(self):
        assert extract_tb_accounts({}) == []

    def test_empty_abnormal_balances(self):
        assert extract_tb_accounts({"abnormal_balances": []}) == []

    def test_single_account(self):
        result = {"abnormal_balances": [{"account": "Cash", "amount": 100}]}
        assert extract_tb_accounts(result) == ["Cash"]

    def test_multiple_accounts_deduped_sorted(self):
        result = {
            "abnormal_balances": [
                {"account": "Rent Expense"},
                {"account": "Cash"},
                {"account": "Rent Expense"},
                {"account": "Accounts Receivable"},
            ]
        }
        assert extract_tb_accounts(result) == [
            "Accounts Receivable",
            "Cash",
            "Rent Expense",
        ]

    def test_missing_account_field(self):
        result = {"abnormal_balances": [{"issue": "something", "amount": 100}]}
        assert extract_tb_accounts(result) == []

    def test_blank_account_filtered(self):
        result = {"abnormal_balances": [{"account": ""}, {"account": "  "}, {"account": "Cash"}]}
        assert extract_tb_accounts(result) == ["Cash"]


class TestExtractMultiPeriodAccounts:
    """Extract from Multi-Period significant_movements."""

    def test_empty_result(self):
        assert extract_multi_period_accounts({}) == []

    def test_filters_by_significance(self):
        result = {
            "significant_movements": [
                {"account_name": "Cash", "significance": "material"},
                {"account_name": "Petty Cash", "significance": "minor"},
                {"account_name": "AR", "significance": "significant"},
            ]
        }
        accounts = extract_multi_period_accounts(result)
        assert accounts == ["AR", "Cash"]

    def test_uses_account_fallback(self):
        result = {
            "significant_movements": [
                {"account": "Cash", "significance": "material"},
            ]
        }
        assert extract_multi_period_accounts(result) == ["Cash"]

    def test_deduplication(self):
        result = {
            "significant_movements": [
                {"account_name": "Cash", "significance": "material"},
                {"account_name": "Cash", "significance": "significant"},
            ]
        }
        assert extract_multi_period_accounts(result) == ["Cash"]


class TestExtractJeAccounts:
    """Extract from JE Testing test_results."""

    def test_empty_result(self):
        assert extract_je_accounts({}) == []

    def test_single_flagged_entry(self):
        result = {"test_results": [{"flagged_entries": [{"entry": {"account": "Office Supplies"}}]}]}
        assert extract_je_accounts(result) == ["Office Supplies"]

    def test_multiple_tests_deduped(self):
        result = {
            "test_results": [
                {
                    "flagged_entries": [
                        {"entry": {"account": "Cash"}},
                        {"entry": {"account": "Revenue"}},
                    ]
                },
                {
                    "flagged_entries": [
                        {"entry": {"account": "Cash"}},
                    ]
                },
            ]
        }
        assert extract_je_accounts(result) == ["Cash", "Revenue"]

    def test_missing_entry_key(self):
        result = {"test_results": [{"flagged_entries": [{"issue": "bad"}]}]}
        assert extract_je_accounts(result) == []


class TestExtractApAccounts:
    """Extract from AP Testing (gl_account field)."""

    def test_empty_result(self):
        assert extract_ap_accounts({}) == []

    def test_gl_account_extraction(self):
        result = {
            "test_results": [
                {
                    "flagged_entries": [
                        {"entry": {"gl_account": "6100 - Office Supplies"}},
                        {"entry": {"gl_account": "6200 - Travel"}},
                    ]
                }
            ]
        }
        assert extract_ap_accounts(result) == [
            "6100 - Office Supplies",
            "6200 - Travel",
        ]


class TestExtractRevenueAccounts:
    """Extract from Revenue Testing (account_name field)."""

    def test_empty_result(self):
        assert extract_revenue_accounts({}) == []

    def test_account_name_extraction(self):
        result = {
            "test_results": [
                {
                    "flagged_entries": [
                        {"entry": {"account_name": "Sales Revenue"}},
                        {"entry": {"account_name": "Service Revenue"}},
                    ]
                }
            ]
        }
        assert extract_revenue_accounts(result) == [
            "Sales Revenue",
            "Service Revenue",
        ]


class TestExtractArAgingAccounts:
    """Extract from AR Aging (account_name field)."""

    def test_empty_result(self):
        assert extract_ar_aging_accounts({}) == []

    def test_account_name_extraction(self):
        result = {
            "test_results": [
                {
                    "flagged_entries": [
                        {"entry": {"account_name": "AR - Trade"}},
                    ]
                }
            ]
        }
        assert extract_ar_aging_accounts(result) == ["AR - Trade"]


class TestAccountExtractorRegistry:
    """Verify ACCOUNT_EXTRACTORS registry."""

    def test_registry_has_expected_tools(self):
        expected = {
            "trial_balance",
            "multi_period",
            "journal_entry_testing",
            "ap_testing",
            "revenue_testing",
            "ar_aging",
            "flux_analysis",
        }
        assert set(ACCOUNT_EXTRACTORS.keys()) == expected

    def test_all_extractors_callable(self):
        for name, func in ACCOUNT_EXTRACTORS.items():
            assert callable(func), f"{name} extractor is not callable"
            # Should handle empty dicts without error
            assert isinstance(func({}), list)


# ---------------------------------------------------------------------------
# TestToolRunFlaggedAccounts — model column + to_dict
# ---------------------------------------------------------------------------


class TestToolRunFlaggedAccounts:
    """Test ToolRun.flagged_accounts column and to_dict parsing."""

    def test_toolrun_to_dict_with_flagged_accounts(self):
        from engagement_model import ToolName, ToolRun, ToolRunStatus

        run = ToolRun(
            id=1,
            engagement_id=10,
            tool_name=ToolName.TRIAL_BALANCE,
            run_number=1,
            status=ToolRunStatus.COMPLETED,
            flagged_accounts=json.dumps(["Cash", "Rent"]),
        )
        d = run.to_dict()
        assert d["flagged_accounts"] == ["Cash", "Rent"]

    def test_toolrun_to_dict_without_flagged_accounts(self):
        from engagement_model import ToolName, ToolRun, ToolRunStatus

        run = ToolRun(
            id=2,
            engagement_id=10,
            tool_name=ToolName.AP_TESTING,
            run_number=1,
            status=ToolRunStatus.COMPLETED,
            flagged_accounts=None,
        )
        d = run.to_dict()
        assert d["flagged_accounts"] == []


# ---------------------------------------------------------------------------
# TestConvergenceAggregation — EngagementManager.get_convergence_index
# ---------------------------------------------------------------------------


class TestConvergenceAggregation:
    """Test convergence index aggregation logic.

    Uses in-memory SQLite via conftest.py fixtures.
    """

    @pytest.fixture()
    def setup_engagement(self, db_session):
        """Create a user, client, and engagement for testing."""
        from datetime import UTC, datetime

        from engagement_manager import EngagementManager
        from models import Client, User

        user = User(
            email="convergence@test.com",
            hashed_password="hashed",
            name="Test User",
        )
        db_session.add(user)
        db_session.flush()

        client = Client(
            user_id=user.id,
            name="Test Client",
        )
        db_session.add(client)
        db_session.flush()

        manager = EngagementManager(db_session)
        engagement = manager.create_engagement(
            user_id=user.id,
            client_id=client.id,
            period_start=datetime(2025, 1, 1, tzinfo=UTC),
            period_end=datetime(2025, 12, 31, tzinfo=UTC),
        )

        return manager, engagement, user

    def test_no_runs_returns_empty(self, setup_engagement):
        manager, engagement, _ = setup_engagement
        result = manager.get_convergence_index(engagement.id)
        assert result == []

    def test_single_tool_single_account(self, setup_engagement):
        from engagement_model import ToolName, ToolRunStatus

        manager, engagement, _ = setup_engagement
        manager.record_tool_run(
            engagement_id=engagement.id,
            tool_name=ToolName.TRIAL_BALANCE,
            status=ToolRunStatus.COMPLETED,
            flagged_accounts=["Cash"],
        )

        result = manager.get_convergence_index(engagement.id)
        assert len(result) == 1
        assert result[0]["account"] == "Cash"
        assert result[0]["convergence_count"] == 1
        assert result[0]["tools_flagging_it"] == ["trial_balance"]

    def test_multi_tool_convergence(self, setup_engagement):
        from engagement_model import ToolName, ToolRunStatus

        manager, engagement, _ = setup_engagement
        manager.record_tool_run(
            engagement_id=engagement.id,
            tool_name=ToolName.TRIAL_BALANCE,
            status=ToolRunStatus.COMPLETED,
            flagged_accounts=["Cash", "Rent Expense"],
        )
        manager.record_tool_run(
            engagement_id=engagement.id,
            tool_name=ToolName.JOURNAL_ENTRY_TESTING,
            status=ToolRunStatus.COMPLETED,
            flagged_accounts=["Cash", "Office Supplies"],
        )
        manager.record_tool_run(
            engagement_id=engagement.id,
            tool_name=ToolName.REVENUE_TESTING,
            status=ToolRunStatus.COMPLETED,
            flagged_accounts=["Cash", "Sales Revenue"],
        )

        result = manager.get_convergence_index(engagement.id)

        # Cash should be first with count=3
        assert result[0]["account"] == "Cash"
        assert result[0]["convergence_count"] == 3
        assert set(result[0]["tools_flagging_it"]) == {
            "trial_balance",
            "journal_entry_testing",
            "revenue_testing",
        }

        # Others have count=1, sorted alphabetically
        names = [r["account"] for r in result if r["convergence_count"] == 1]
        assert names == ["Office Supplies", "Rent Expense", "Sales Revenue"]

    def test_latest_run_only(self, setup_engagement):
        """Only the latest completed run per tool should be used."""
        from engagement_model import ToolName, ToolRunStatus

        manager, engagement, _ = setup_engagement

        # First run: flagging Cash
        manager.record_tool_run(
            engagement_id=engagement.id,
            tool_name=ToolName.TRIAL_BALANCE,
            status=ToolRunStatus.COMPLETED,
            flagged_accounts=["Cash"],
        )

        # Second run (latest): flagging Rent only
        manager.record_tool_run(
            engagement_id=engagement.id,
            tool_name=ToolName.TRIAL_BALANCE,
            status=ToolRunStatus.COMPLETED,
            flagged_accounts=["Rent Expense"],
        )

        result = manager.get_convergence_index(engagement.id)
        accounts = [r["account"] for r in result]
        assert "Rent Expense" in accounts
        assert "Cash" not in accounts  # From older run

    def test_a_clean_re_run_clears_the_tools_accounts(self, setup_engagement):
        """AP flags "2000 AP", then an AP run flags nothing; the TB run still flags "2000 AP" and "1000 Cash".

        After the first two runs 2000 AP is listed by 2 tools. The clean AP run leaves the TB run only:
        both accounts are listed by 1 tool. A clean TB run then leaves nothing.
        """
        from engagement_model import ToolName, ToolRunStatus

        manager, engagement, _ = setup_engagement

        def run(tool, accounts, status=ToolRunStatus.COMPLETED):
            manager.record_tool_run(
                engagement_id=engagement.id, tool_name=tool, status=status, flagged_accounts=accounts
            )
            return {r["account"]: r["tools_flagging_it"] for r in manager.get_convergence_index(engagement.id)}

        run(ToolName.AP_TESTING, ["2000 AP"])
        assert run(ToolName.TRIAL_BALANCE, ["2000 AP", "1000 Cash"]) == {
            "2000 AP": ["ap_testing", "trial_balance"],
            "1000 Cash": ["trial_balance"],
        }
        assert run(ToolName.AP_TESTING, []) == {"2000 AP": ["trial_balance"], "1000 Cash": ["trial_balance"]}
        # A failed run says nothing about the accounts, so the last completed run stands.
        assert run(ToolName.TRIAL_BALANCE, None, ToolRunStatus.FAILED) == {
            "2000 AP": ["trial_balance"],
            "1000 Cash": ["trial_balance"],
        }
        assert run(ToolName.TRIAL_BALANCE, None) == {}

    def test_failed_run_excluded(self, setup_engagement):
        """Failed runs should be excluded from convergence."""
        from engagement_model import ToolName, ToolRunStatus

        manager, engagement, _ = setup_engagement
        manager.record_tool_run(
            engagement_id=engagement.id,
            tool_name=ToolName.TRIAL_BALANCE,
            status=ToolRunStatus.FAILED,
            flagged_accounts=["Cash"],
        )

        result = manager.get_convergence_index(engagement.id)
        assert result == []

    def test_null_flagged_accounts_excluded(self, setup_engagement):
        """Runs without flagged_accounts should be excluded."""
        from engagement_model import ToolName, ToolRunStatus

        manager, engagement, _ = setup_engagement
        manager.record_tool_run(
            engagement_id=engagement.id,
            tool_name=ToolName.BANK_RECONCILIATION,
            status=ToolRunStatus.COMPLETED,
            flagged_accounts=None,
        )

        result = manager.get_convergence_index(engagement.id)
        assert result == []

    def test_sort_order(self, setup_engagement):
        """Results sorted by convergence_count desc, then account name asc."""
        from engagement_model import ToolName, ToolRunStatus

        manager, engagement, _ = setup_engagement
        manager.record_tool_run(
            engagement_id=engagement.id,
            tool_name=ToolName.TRIAL_BALANCE,
            status=ToolRunStatus.COMPLETED,
            flagged_accounts=["Zebra Account", "Alpha Account"],
        )
        manager.record_tool_run(
            engagement_id=engagement.id,
            tool_name=ToolName.JOURNAL_ENTRY_TESTING,
            status=ToolRunStatus.COMPLETED,
            flagged_accounts=["Zebra Account"],
        )

        result = manager.get_convergence_index(engagement.id)
        assert len(result) == 2
        assert result[0]["account"] == "Zebra Account"
        assert result[0]["convergence_count"] == 2
        assert result[1]["account"] == "Alpha Account"
        assert result[1]["convergence_count"] == 1


# ---------------------------------------------------------------------------
# Route registration
# ---------------------------------------------------------------------------


class TestConvergenceRouteRegistration:
    """Verify convergence endpoints are registered."""

    def test_convergence_get_endpoint_registered(self):
        from main import app

        paths = [r.path for r in all_routes(app) if hasattr(r, "path")]
        assert "/engagements/{engagement_id}/convergence" in paths

    def test_convergence_csv_export_endpoint_registered(self):
        from main import app

        paths = [r.path for r in all_routes(app) if hasattr(r, "path")]
        assert "/engagements/{engagement_id}/export/convergence-csv" in paths


# ---------------------------------------------------------------------------
# Flux extractor + A-Z lead sheet cross-refs + convergence coverage
# ---------------------------------------------------------------------------


class TestExtractFluxAccounts:
    """Extract from Flux Analysis items with risk_level != none."""

    def test_empty_result(self):
        assert extract_flux_accounts({}) == []

    def test_empty_items(self):
        assert extract_flux_accounts({"items": []}) == []

    def test_filters_by_risk_level(self):
        result = {
            "items": [
                {"account": "Cash", "risk_level": "high"},
                {"account": "Petty Cash", "risk_level": "none"},
                {"account": "AR", "risk_level": "medium"},
                {"account": "Supplies", "risk_level": "low"},
            ]
        }
        accounts = extract_flux_accounts(result)
        assert accounts == ["AR", "Cash", "Supplies"]

    def test_deduplication(self):
        result = {
            "items": [
                {"account": "Cash", "risk_level": "high"},
                {"account": "Cash", "risk_level": "medium"},
            ]
        }
        assert extract_flux_accounts(result) == ["Cash"]

    def test_missing_account_field(self):
        result = {"items": [{"risk_level": "high"}]}
        assert extract_flux_accounts(result) == []

    def test_blank_account_filtered(self):
        result = {"items": [{"account": "", "risk_level": "high"}, {"account": "Cash", "risk_level": "medium"}]}
        assert extract_flux_accounts(result) == ["Cash"]


class TestFluxAnalysisToolNameEnum:
    """Verify FLUX_ANALYSIS is in the ToolName enum."""

    def test_flux_analysis_exists(self):
        from engagement_model import ToolName

        assert ToolName.FLUX_ANALYSIS.value == "flux_analysis"

    def test_flux_analysis_in_enum_members(self):
        from engagement_model import ToolName

        values = [t.value for t in ToolName]
        assert "flux_analysis" in values


class TestLeadSheetCrossRefs:
    """Verify A-Z lead sheet codes are present in workpaper index."""

    def test_az_codes_in_workpaper_refs(self):
        from engagement_model import ToolName
        from workpaper_index_generator import TOOL_LEAD_SHEET_REFS

        # Multi-Period should have A-Z ref
        refs = TOOL_LEAD_SHEET_REFS[ToolName.MULTI_PERIOD]
        assert any("A-Z" in r for r in refs)

        # JE Testing should have A-Z ref
        refs = TOOL_LEAD_SHEET_REFS[ToolName.JOURNAL_ENTRY_TESTING]
        assert any("A-Z" in r or "GL" in r for r in refs)

    def test_tool_specific_lead_sheet_codes(self):
        from engagement_model import ToolName
        from workpaper_index_generator import TOOL_LEAD_SHEET_REFS

        # AP Testing should reference G (Accounts Payable)
        refs = TOOL_LEAD_SHEET_REFS[ToolName.AP_TESTING]
        assert any("G" in r and "Payable" in r for r in refs)

        # Revenue Testing should reference L (Revenue)
        refs = TOOL_LEAD_SHEET_REFS[ToolName.REVENUE_TESTING]
        assert any("L" in r and "Revenue" in r for r in refs)

        # AR Aging should reference B (Receivables)
        refs = TOOL_LEAD_SHEET_REFS[ToolName.AR_AGING]
        assert any("B" in r and "Receivables" in r for r in refs)

        # Fixed Assets should reference E (PP&E)
        refs = TOOL_LEAD_SHEET_REFS[ToolName.FIXED_ASSET_TESTING]
        assert any("E" in r and "Property" in r for r in refs)

        # Inventory should reference C (Inventory)
        refs = TOOL_LEAD_SHEET_REFS[ToolName.INVENTORY_TESTING]
        assert any("C" in r and "Inventory" in r for r in refs)

    def test_all_tools_have_refs(self):
        from engagement_model import ToolName
        from workpaper_index_generator import TOOL_LEAD_SHEET_REFS

        for tool in ToolName:
            assert tool in TOOL_LEAD_SHEET_REFS, f"{tool.value} missing from TOOL_LEAD_SHEET_REFS"
            assert len(TOOL_LEAD_SHEET_REFS[tool]) > 0

    def test_flux_analysis_has_label_and_refs(self):
        from engagement_model import ToolName
        from workpaper_index_generator import TOOL_LABELS, TOOL_LEAD_SHEET_REFS

        assert ToolName.FLUX_ANALYSIS in TOOL_LABELS
        assert ToolName.FLUX_ANALYSIS in TOOL_LEAD_SHEET_REFS
        assert len(TOOL_LEAD_SHEET_REFS[ToolName.FLUX_ANALYSIS]) > 0


class TestConvergenceResponseCoverage:
    """Verify tools_covered / tools_excluded in convergence response."""

    def test_convergence_constants_defined(self):
        from routes.engagements import CONVERGENCE_EXCLUDED, CONVERGENCE_TOOLS

        assert "flux_analysis" in CONVERGENCE_TOOLS
        assert "trial_balance" in CONVERGENCE_TOOLS

        assert "bank_reconciliation" in CONVERGENCE_EXCLUDED
        assert "statistical_sampling" in CONVERGENCE_EXCLUDED

        # Sizes are derived, not asserted as literals. A convergence tool is exactly a tool with an
        # account extractor, and the two lists must together cover the enum —
        # both relationships are asserted in tests/test_toolname_catalog_parity.py.
        from engagement_model import ToolName
        from shared.account_extractors import ACCOUNT_EXTRACTORS

        assert len(CONVERGENCE_TOOLS) == len(ACCOUNT_EXTRACTORS)
        assert len(CONVERGENCE_TOOLS) + len(CONVERGENCE_EXCLUDED) == len(ToolName)

    def test_no_overlap_between_covered_and_excluded(self):
        from routes.engagements import CONVERGENCE_EXCLUDED, CONVERGENCE_TOOLS

        overlap = set(CONVERGENCE_TOOLS) & set(CONVERGENCE_EXCLUDED)
        assert overlap == set()

    def test_all_tool_names_accounted_for(self):
        from engagement_model import ToolName
        from routes.engagements import CONVERGENCE_EXCLUDED, CONVERGENCE_TOOLS

        all_covered = set(CONVERGENCE_TOOLS) | set(CONVERGENCE_EXCLUDED)
        all_tools = {t.value for t in ToolName}
        assert all_covered == all_tools
