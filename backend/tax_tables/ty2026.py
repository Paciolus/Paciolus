"""Tax year 2026 — read from primary sources on 2026-11-24.

Every figure was read from an IRS page or document. The excerpt is the sentence
it came from. ssa.gov refused automated reads (HTTP 403), so the Social Security
wage base was first quoted from IRS Tax Topic 751; a reviewer may also check it
at https://www.ssa.gov/oact/cola/cbb.html.

Tax Topic 751 is a live page and states the 2027 base ($192,300), so the 2026 base ($184,500, unchanged)
cites the archived IRS Publication 15 (2026), which cannot move on to another year. The rates and the
$200,000 threshold still cite Tax Topic 751: they are fixed by statute, so next year's page states them too.
``--check-built-in`` read the same $184,500 from Publication 15 (2026) on 2026-12-16.

Signed off by Collin McGee on 2026-12-05. The sources are final documents.
Every figure was read again from its cited URL on 2026-12-05
(``scripts/fetch_tax_tables.py --check-built-in``): all matched.

The 1099-INT web page now shows the Rev. December 2026 instructions (the table
cited Rev. January 2024 when it was read on 2026-11-24); both state the $10
sentence quoted below. The
new revision adds "or at least $2,000 of interest paid in the course of your
trade or business" — interest a business (not a bank) pays, reportable under
IRC §6041. The tool applies the $10 figure to all interest, so that threshold
never hides such a payee; it may list one below $2,000.

Not modelled, as in 2025: the higher SIMPLE limits for employers with 25 or
fewer employees or that elect them (IRC §408(p)(2)(E)(i); $18,100 deferral and
$3,850 age-50 catch-up for 2026 per Notice 2025-67). A SIMPLE plan using them is
checked against the standard figures.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from tax_tables._schema import TRADE_OR_BUSINESS, Figure, SignOff, TaxYearTable, ThresholdFigure, W2Figures

TAX_YEAR = 2026

_TT751 = "https://www.irs.gov/taxtopics/tc751"
_P15 = "https://www.irs.gov/pub/irs-prior/p15--2026.pdf"
_N25_67 = "https://www.irs.gov/pub/irs-drop/n-25-67.pdf"
_RP25_19 = "https://www.irs.gov/pub/irs-drop/rp-25-19.pdf"
_P969 = "https://www.irs.gov/publications/p969"
_I1099MEC = "https://www.irs.gov/instructions/i1099mec"
_I1099INT = "https://www.irs.gov/instructions/i1099int"

_NOTICE = "IRS Notice 2025-67"
_THRESHOLD_2000 = (
    "For tax years beginning after 2025, the minimum threshold amount for reporting certain payments ... "
    "increased to $2,000 and may be adjusted for inflation beginning in calendar year 2027."
)

W2 = W2Figures(
    ss_wage_base=Figure(
        Decimal("184500"),
        "SSA 2026 contribution and benefit base, as stated in IRS Publication 15 (2026)",
        _P15,
        "The social security wage base limit is $184,500.",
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
        Decimal("4400"),
        "IRC §223(b)(2)(A); Rev. Proc. 2025-19",
        _RP25_19,
        "For calendar year 2026, the annual limitation on deductions under § 223(b)(2)(A) for an individual "
        "with self-only coverage under a high deductible health plan is $4,400.",
    ),
    hsa_family=Figure(
        Decimal("8750"),
        "IRC §223(b)(2)(B); Rev. Proc. 2025-19",
        _RP25_19,
        "... § 223(b)(2)(B) for an individual with family coverage under a high deductible health plan is $8,750.",
    ),
    limit_401k_elective=Figure(
        Decimal("24500"),
        f"IRC §402(g); {_NOTICE}",
        _N25_67,
        "... is increased from $23,500 to $24,500.",
    ),
    limit_401k_catchup_50=Figure(
        Decimal("8000"),
        f"IRC §414(v)(2)(B)(i); {_NOTICE}",
        _N25_67,
        "... individuals aged 50 or over is increased from $7,500 to $8,000.",
    ),
    limit_401k_catchup_60_63=Figure(
        Decimal("11250"),
        f"IRC §414(v)(2)(E)(i) (SECURE 2.0 §109); {_NOTICE}",
        _N25_67,
        "... who attain age 60, 61, 62, or 63 in 2026 remains $11,250.",
    ),
    limit_simple_ira=Figure(
        Decimal("17000"),
        f"IRC §408(p)(2)(E); {_NOTICE}",
        _N25_67,
        "... salary reduction contributions under a SIMPLE retirement account or elective contributions under "
        "a SIMPLE 401(k) plan is increased from $16,500 to $17,000.",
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
        _N25_67,
        "... section 414(v)(2)(B)(ii) ... aged 50 or over is increased from $3,500 to $4,000.",
    ),
    limit_simple_catchup_60_63=Figure(
        Decimal("5250"),
        f"IRC §414(v)(2)(E)(ii) (SECURE 2.0 §109); {_NOTICE}",
        _N25_67,
        "... section 414(v)(2)(E)(ii) ... age 60, 61, 62, or 63 in 2026 remains $5,250.",
    ),
    catchup_source=(
        "IRC §223(b)(3)(B) (HSA age-55 catch-up, $1,000, statutory); "
        f"IRC §414(v) and {_NOTICE} (SIMPLE catch-up $4,000; age 60-63 $5,250)"
    ),
    source=f"{_NOTICE} (retirement limits); SSA 2026 wage base (IRS Publication 15 (2026)); Rev. Proc. 2025-19 (HSA)",
    verified_by=(
        "Read from the IRS sources cited per figure on 2026-11-24 (Sprint 860). "
        "Practitioner sign-off: see the tax-year table's sign-off record."
    ),
)

_MEC = "IRS Instructions for Forms 1099-MISC and 1099-NEC"

FORM_1099: tuple[ThresholdFigure, ...] = (
    # The 2026 form numbers the NEC amount box 1a; the threshold is the same.
    ThresholdFigure(
        "1099-NEC",
        1,
        "Nonemployee compensation",
        Figure(
            Decimal("2000"),
            f"IRC §6041A as amended by the One Big Beautiful Bill Act (2025); {_MEC}",
            _I1099MEC,
            "Enter nonemployee compensation (NEC) of $2,000 or more.",
        ),
    ),
    ThresholdFigure(
        "1099-MISC",
        1,
        "Rents",
        Figure(Decimal("2000"), f"IRC §6041 as amended (2025); {_MEC}", _I1099MEC, _THRESHOLD_2000),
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
        Figure(Decimal("2000"), f"IRC §6041 as amended (2025); {_MEC}", _I1099MEC, _THRESHOLD_2000),
    ),
    ThresholdFigure(
        "1099-MISC",
        6,
        "Medical and health care payments",
        Figure(Decimal("2000"), f"IRC §6041 as amended (2025); {_MEC}", _I1099MEC, _THRESHOLD_2000),
    ),
    # Unchanged at $600: gross proceeds (box 10) are not among the payments the
    # 2025 change raised. Attorney *fees* are nonemployee compensation (NEC, $2,000).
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
            Decimal("2000"),
            "IRC §6041 as amended (2025); IRS Instructions for Forms 1099-INT and 1099-OID (Rev. December 2026)",
            _I1099INT,
            "at least $2,000 of interest paid in the course of your trade or business",
        ),
        needs_confirmation=True,
        payer=TRADE_OR_BUSINESS,
    ),
)

_SIGN_OFF = SignOff(signed_off_by="Collin McGee", signed_off_on=date(2026, 12, 5), sources_final=True)

TABLE = TaxYearTable(
    tax_year=TAX_YEAR,
    w2=W2,
    form_1099=FORM_1099,
    sources_read_on=date(2026, 11, 24),
    sign_offs={
        "w2_reconciliation": _SIGN_OFF,
        "form_1099": _SIGN_OFF,
    },
    acknowledged_large_moves={
        "1099-INT box 1, trade or business": "One Big Beautiful Bill Act (2025): $600 → $2,000 for payments after 2025.",
        "limit_simple_catchup_50": "Notice 2025-67: increased from $3,500 to $4,000 (14%).",
        "1099-NEC box 1": "One Big Beautiful Bill Act (2025): $600 → $2,000 for payments after 2025.",
        "1099-MISC box 1": "One Big Beautiful Bill Act (2025): $600 → $2,000 for payments after 2025.",
        "1099-MISC box 3": "One Big Beautiful Bill Act (2025): $600 → $2,000 for payments after 2025.",
        "1099-MISC box 6": "One Big Beautiful Bill Act (2025): $600 → $2,000 for payments after 2025.",
    },
)
