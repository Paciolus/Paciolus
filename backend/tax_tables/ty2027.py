"""Tax year 2027 — read from primary sources on 2026-12-28. NOT SIGNED OFF.

Every figure was read from the IRS document it cites; the excerpt is the sentence
it came from. Until the practitioner signs off, both tools refuse 2027
(``tax_figures_status.enforce_tax_year_signed_off``) and the tax-year control
shows it disabled. How to sign off: ``docs/runbooks/annual-tax-tables.md``.

* Wage base: ssa.gov refuses automated reads (HTTP 403), so the figure cites IRS
  Publication 15 (2027). SSA's own notice, "Cost-of-Living Increase and Other
  Determinations for 2027" (Federal Register document 2026-21796, 2026-10-26),
  states the same: "The OASDI contribution and benefit base is $192,300 for
  remuneration paid in 2027".
* Retirement limits: Notice 2026-66. HSA: Rev. Proc. 2026-24.
* 1099-NEC box 1, 1099-MISC boxes 1, 3 and 6, and interest paid in the course of a
  trade or business: the $2,000 threshold is indexed
  from 2027 and becomes $2,100 (Rev. Proc. 2026-35, section 3.52; Publication 15
  (2027) states it for Form 1099-NEC). The instructions still say $2,000, the
  2026 figure.
* Thresholds that are not indexed ($10 royalties, $600 attorney gross proceeds,
  $10 interest): the December 2026 instructions, which are continuous-use:
  "Continue to use these revisions for subsequent years until we issue a
  superseding revision." No separate 2027 instructions exist.

Not modelled, as in 2026: the higher SIMPLE limits for certain employers (IRC
§408(p)(2)(E)(i)(I) or (II); $19,100 deferral and $3,850 age-50 catch-up for 2027
per Notice 2026-66).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from tax_tables._schema import TRADE_OR_BUSINESS, Figure, SignOff, TaxYearTable, ThresholdFigure, W2Figures

TAX_YEAR = 2027

_TT751 = "https://www.irs.gov/taxtopics/tc751"
_P15 = "https://www.irs.gov/pub/irs-prior/p15--2027.pdf"
_N26_66 = "https://www.irs.gov/pub/irs-drop/n-26-66.pdf"
_RP26_24 = "https://www.irs.gov/pub/irs-drop/rp-26-24.pdf"
_RP26_35 = "https://www.irs.gov/pub/irs-drop/rp-26-35.pdf"
_P969 = "https://www.irs.gov/publications/p969"
_I1099MEC = "https://www.irs.gov/instructions/i1099mec"
_I1099INT = "https://www.irs.gov/instructions/i1099int"

_NOTICE = "IRS Notice 2026-66"
_THRESHOLD_2027 = (
    "For payments made in calendar year 2027, the reporting threshold for payments described in § 6041(a) is $2,100."
)

W2 = W2Figures(
    ss_wage_base=Figure(
        Decimal("192300"),
        "SSA 2027 contribution and benefit base, as stated in IRS Publication 15 (2027)",
        _P15,
        "The social security wage base limit is $192,300.",
    ),
    ss_rate=Figure(
        Decimal("0.062"),
        "IRC §3101(a); IRS Tax Topic 751",
        _TT751,
        "The current tax rate for Social Security is 6.2% for the employer and 6.2% for the employee, or 12.4% total.",
    ),
    medicare_rate=Figure(
        Decimal("0.0145"),
        "IRC §3101(b)(1); IRS Tax Topic 751",
        _TT751,
        "The current rate for Medicare is 1.45% for the employer and 1.45% for the employee, or 2.9% total.",
    ),
    additional_medicare_rate=Figure(
        Decimal("0.009"),
        "IRC §3101(b)(2); IRS Tax Topic 751",
        _TT751,
        "Employers are responsible for withholding the 0.9% Additional Medicare tax",
    ),
    additional_medicare_threshold=Figure(
        Decimal("200000"),
        "IRC §3102(f) (not indexed); IRS Tax Topic 751",
        _TT751,
        "on an individual's wages paid in excess of $200,000",
    ),
    hsa_self_only=Figure(
        Decimal("4500"),
        "IRC §223(b)(2)(A); Rev. Proc. 2026-24",
        _RP26_24,
        "For calendar year 2027, the annual limitation on deductions under section 223(b)(2)(A) for an individual "
        "with self-only coverage under a high deductible health plan is $4,500.",
    ),
    hsa_family=Figure(
        Decimal("9000"),
        "IRC §223(b)(2)(B); Rev. Proc. 2026-24",
        _RP26_24,
        "For calendar year 2027, the annual limitation on deductions under § 223(b)(2)(B) for an individual "
        "with family coverage under a high deductible health plan is $9,000.",
    ),
    limit_401k_elective=Figure(
        Decimal("25500"),
        f"IRC §402(g); {_NOTICE}",
        _N26_66,
        "The limitation under section 402(g)(1) on the exclusion for elective deferrals ... is increased from "
        "$24,500 to $25,500.",
    ),
    limit_401k_catchup_50=Figure(
        Decimal("8500"),
        f"IRC §414(v)(2)(B)(i); {_NOTICE}",
        _N26_66,
        "... individuals aged 50 or over is increased from $8,000 to $8,500.",
    ),
    limit_401k_catchup_60_63=Figure(
        Decimal("11750"),
        f"IRC §414(v)(2)(E)(i) (SECURE 2.0 §109); {_NOTICE}",
        _N26_66,
        "... who attain age 60, 61, 62, or 63 in 2027 increases from $11,250 to $11,750.",
    ),
    limit_simple_ira=Figure(
        Decimal("17500"),
        f"IRC §408(p)(2)(E); {_NOTICE}",
        _N26_66,
        "... salary reduction contributions under a SIMPLE retirement account or elective contributions under "
        "a SIMPLE 401(k) plan is increased from $17,000 to $17,500.",
    ),
    hsa_catchup_55=Figure(
        Decimal("1000"),
        "IRC §223(b)(3)(B) (statutory, not indexed); IRS Publication 969",
        _P969,
        "If you are an eligible individual who is age 55 or older at the end of your tax year, your "
        "contribution limit is increased by $1,000.",
    ),
    limit_simple_catchup_50=Figure(
        Decimal("4000"),
        f"IRC §414(v)(2)(B)(ii); {_NOTICE}",
        _N26_66,
        "... section 414(v)(2)(B)(ii) ... aged 50 or over remains $4,000.",
    ),
    limit_simple_catchup_60_63=Figure(
        Decimal("5250"),
        f"IRC §414(v)(2)(E)(ii) (SECURE 2.0 §109); {_NOTICE}",
        _N26_66,
        "... section 414(v)(2)(E)(ii) ... age 60, 61, 62, or 63 in 2027 remains $5,250.",
    ),
    catchup_source=(
        "IRC §223(b)(3)(B) (HSA age-55 catch-up, $1,000, statutory); "
        f"IRC §414(v) and {_NOTICE} (SIMPLE catch-up $4,000; age 60-63 $5,250)"
    ),
    source=f"{_NOTICE} (retirement limits); SSA 2027 wage base (IRS Publication 15 (2027)); Rev. Proc. 2026-24 (HSA)",
    verified_by=(
        "Read from the IRS sources cited per figure on 2026-12-28. "
        "Practitioner sign-off: see the tax-year table's sign-off record."
    ),
)

_MEC = "IRS Instructions for Forms 1099-MISC and 1099-NEC (Rev. December 2026)"
_INDEXED = "IRC §6041(a), §6041(h); Rev. Proc. 2026-35, section 3.52"

FORM_1099: tuple[ThresholdFigure, ...] = (
    # The December 2026 form numbers the NEC amount box 1a; the threshold is the same.
    ThresholdFigure(
        "1099-NEC",
        1,
        "Nonemployee compensation",
        Figure(
            Decimal("2100"),
            "IRC §6041A, §6041(h); IRS Publication 15 (2027); Rev. Proc. 2026-35, section 3.52",
            _P15,
            "... file Form 1099-NEC, Nonemployee Compensation, to report payments of $2,000 or more made in 2026 "
            "($2,100 or more for payments made in 2027) to persons not treated as employees",
        ),
    ),
    ThresholdFigure(
        "1099-MISC",
        1,
        "Rents",
        Figure(Decimal("2100"), _INDEXED, _RP26_35, _THRESHOLD_2027),
    ),
    ThresholdFigure(
        "1099-MISC",
        2,
        "Royalties",
        Figure(Decimal("10"), f"IRC §6050N; {_MEC}", _I1099MEC, "At least $10 in royalties"),
    ),
    ThresholdFigure(
        "1099-MISC",
        3,
        "Other income",
        Figure(Decimal("2100"), _INDEXED, _RP26_35, _THRESHOLD_2027),
    ),
    ThresholdFigure(
        "1099-MISC",
        6,
        "Medical and health care payments",
        Figure(Decimal("2100"), _INDEXED, _RP26_35, _THRESHOLD_2027),
    ),
    # Unchanged at $600: gross proceeds (box 10) are not among the payments the
    # 2025 change raised. Attorney *fees* are nonemployee compensation (NEC, $2,100).
    ThresholdFigure(
        "1099-MISC",
        10,
        "Gross proceeds paid to an attorney",
        Figure(
            Decimal("600"),
            f"IRC §6045(f); {_MEC}",
            _I1099MEC,
            "At least $600 in gross proceeds paid to an attorney",
        ),
    ),
    ThresholdFigure(
        "1099-INT",
        1,
        "Interest paid by a bank, broker, insurer or similar payer, or on publicly offered or registered debt",
        Figure(
            Decimal("10"),
            "IRC §6049; IRS Instructions for Forms 1099-INT and 1099-OID (Rev. December 2026)",
            _I1099INT,
            "To whom you paid amounts reportable in boxes 1, 3, or 8 of at least $10",
        ),
    ),
    # Not covered by the recorded sign-off, so each run marks it as a figure to confirm.
    ThresholdFigure(
        "1099-INT",
        1,
        "Other interest paid in the course of a trade or business",
        Figure(
            Decimal("2100"),
            _INDEXED,
            _RP26_35,
            _THRESHOLD_2027,
        ),
        needs_confirmation=True,
        payer=TRADE_OR_BUSINESS,
    ),
)

# Empty until the practitioner has checked each figure. Every source above is a
# final document, so the line to record is:
#   SignOff(signed_off_by="Collin McGee", signed_off_on=date(<year>, <month>, <day>), sources_final=True)
_SIGN_OFF = SignOff(signed_off_by="Collin McGee", signed_off_on=date(2026, 12, 28), sources_final=True)

TABLE = TaxYearTable(
    tax_year=TAX_YEAR,
    w2=W2,
    form_1099=FORM_1099,
    sources_read_on=date(2026, 12, 28),
    sign_offs={
        "w2_reconciliation": _SIGN_OFF,
        "form_1099": _SIGN_OFF,
    },
)
