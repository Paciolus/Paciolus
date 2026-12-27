"""Every tool that builds a methodology record, by tools_registry slug (Sprint 1088)."""

from shared.methodology_ap_testing import AP_METHODOLOGY
from shared.methodology_ar_aging import AR_METHODOLOGY
from shared.methodology_bank_reconciliation import BANK_RECONCILIATION_METHODOLOGY
from shared.methodology_book_to_tax import BOOK_TO_TAX_METHODOLOGY
from shared.methodology_cash_flow_projector import CASH_FLOW_METHODOLOGY
from shared.methodology_fixed_asset_testing import FIXED_ASSET_METHODOLOGY
from shared.methodology_form_1099 import FORM_1099_METHODOLOGY
from shared.methodology_intercompany_elimination import INTERCOMPANY_METHODOLOGY
from shared.methodology_inventory_testing import INVENTORY_METHODOLOGY
from shared.methodology_je_testing import JE_METHODOLOGY
from shared.methodology_multi_period import MULTI_PERIOD_METHODOLOGY
from shared.methodology_payroll_testing import PAYROLL_METHODOLOGY
from shared.methodology_record import MethodologySpec
from shared.methodology_revenue_testing import REVENUE_METHODOLOGY
from shared.methodology_sod_checker import SOD_METHODOLOGY
from shared.methodology_statistical_sampling import STATISTICAL_SAMPLING_METHODOLOGY
from shared.methodology_three_way_match import THREE_WAY_MATCH_METHODOLOGY
from shared.methodology_trial_balance import TRIAL_BALANCE_METHODOLOGY
from shared.methodology_w2_reconciliation import W2_METHODOLOGY

SPECS: dict[str, MethodologySpec] = {
    spec.tool: spec
    for spec in (
        AP_METHODOLOGY,
        AR_METHODOLOGY,
        BANK_RECONCILIATION_METHODOLOGY,
        BOOK_TO_TAX_METHODOLOGY,
        CASH_FLOW_METHODOLOGY,
        FIXED_ASSET_METHODOLOGY,
        FORM_1099_METHODOLOGY,
        INTERCOMPANY_METHODOLOGY,
        INVENTORY_METHODOLOGY,
        JE_METHODOLOGY,
        MULTI_PERIOD_METHODOLOGY,
        PAYROLL_METHODOLOGY,
        REVENUE_METHODOLOGY,
        SOD_METHODOLOGY,
        STATISTICAL_SAMPLING_METHODOLOGY,
        THREE_WAY_MATCH_METHODOLOGY,
        TRIAL_BALANCE_METHODOLOGY,
        W2_METHODOLOGY,
    )
}
