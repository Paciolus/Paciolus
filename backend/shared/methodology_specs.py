"""Every tool that builds a methodology record, by tools_registry slug (Sprint 1088)."""

from shared.methodology_ap_testing import AP_METHODOLOGY
from shared.methodology_je_testing import JE_METHODOLOGY
from shared.methodology_payroll_testing import PAYROLL_METHODOLOGY
from shared.methodology_record import MethodologySpec

SPECS: dict[str, MethodologySpec] = {spec.tool: spec for spec in (AP_METHODOLOGY, JE_METHODOLOGY, PAYROLL_METHODOLOGY)}
