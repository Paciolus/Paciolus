"""Tax year 2025 — re-read from primary sources on 2026-12-05.

The W-2 figures include the catch-ups. The 1099 table also serves every tax year before 2025 — the $600
rules applied for decades.

Every figure was read from the IRS document for 2025, and the URL and the sentence that states it are
recorded. The documents are the 2025 editions, pinned to their archive URLs (``irs.gov/pub/irs-prior/...``),
so the link keeps showing the 2025 text after the IRS publishes the next year's:

* IRS Publication 15 (2025) — Social Security wage base, the three rates and
  the Additional Medicare threshold (ssa.gov refuses automated reads).
* IRS Notice 2024-80 — 401(k) and SIMPLE limits and catch-ups.
* Rev. Proc. 2024-25 — HSA self-only and family.
* IRS Publication 969 (2025) — HSA age-55 catch-up.
* Instructions for Forms 1099-MISC and 1099-NEC (Rev. April 2025).
* Instructions for Forms 1099-INT and 1099-OID (Rev. January 2024), the
  revision in force for tax year 2025 (the next is Rev. December 2026).

Signed off by Collin McGee on 2026-12-05.

Not modelled: the higher SIMPLE limit for employers that qualify under IRC
§408(p)(2)(E)(i)(I) or (II) ($17,600 for 2025 per Notice 2024-80). Such a plan
is checked against the standard figure.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from tax_tables._schema import TRADE_OR_BUSINESS, Figure, SignOff, TaxYearTable, ThresholdFigure, W2Figures

TAX_YEAR = 2025

_P15 = "https://www.irs.gov/pub/irs-prior/p15--2025.pdf"
_N24_80 = "https://www.irs.gov/pub/irs-drop/n-24-80.pdf"
_RP24_25 = "https://www.irs.gov/pub/irs-drop/rp-24-25.pdf"
_P969 = "https://www.irs.gov/pub/irs-prior/p969--2025.pdf"
_I1099MEC = "https://www.irs.gov/pub/irs-prior/i1099mec--2025.pdf"
_I1099INT = "https://www.irs.gov/pub/irs-prior/i1099int--2024.pdf"

_PUB15 = "IRS Publication 15 (2025)"
_NOTICE = "IRS Notice 2024-80"
_RP = "Rev. Proc. 2024-25"
_MEC = "IRS Instructions for Forms 1099-MISC and 1099-NEC (Rev. April 2025)"
_INT = "IRS Instructions for Forms 1099-INT and 1099-OID (Rev. January 2024)"

# One sentence in the MISC instructions lists every $600 box.
_MISC_600 = (
    "At least $600 in: 1. Rents (box 1); 2. Prizes and awards, including certain non-government grants "
    "(box 3); 3. Other income payments (box 3); ... 6. Medical and health care payments (box 6); ... "
    "8. Gross proceeds paid to an attorney (box 10)"
)

W2 = W2Figures(
    ss_wage_base=Figure(
        Decimal("176100"),
        f"SSA 2025 contribution and benefit base, as stated in {_PUB15}",
        _P15,
        "The social security wage base limit is $176,100.",
    ),
    ss_rate=Figure(
        Decimal("0.062"),
        f"IRC §3101(a); {_PUB15}",
        _P15,
        "For 2025, the social security tax rate is 6.2% (amount withheld) each for the employer and employee "
        "(12.4% total).",
    ),
    medicare_rate=Figure(
        Decimal("0.0145"),
        f"IRC §3101(b)(1); {_PUB15}",
        _P15,
        "The tax rate for Medicare is 1.45% (amount withheld) each for the employee and employer (2.9% total).",
    ),
    additional_medicare_rate=Figure(
        Decimal("0.009"),
        f"IRC §3101(b)(2); {_PUB15}",
        _P15,
        "In addition to withholding Medicare tax at 1.45%, you must withhold a 0.9% Additional Medicare Tax "
        "from wages you pay to an employee in excess of $200,000 in a calendar year.",
    ),
    additional_medicare_threshold=Figure(
        Decimal("200000"),
        f"IRC §3102(f) (not indexed); {_PUB15}",
        _P15,
        "... you must withhold a 0.9% Additional Medicare Tax from wages you pay to an employee in excess of "
        "$200,000 in a calendar year.",
    ),
    hsa_self_only=Figure(
        Decimal("4300"),
        f"IRC §223(b)(2)(A); {_RP}",
        _RP24_25,
        "For calendar year 2025, the annual limitation on deductions under § 223(b)(2)(A) for an individual "
        "with self-only coverage under a high deductible health plan is $4,300.",
    ),
    hsa_family=Figure(
        Decimal("8550"),
        f"IRC §223(b)(2)(B); {_RP}",
        _RP24_25,
        "For calendar year 2025, the annual limitation on deductions under § 223(b)(2)(B) for an individual "
        "with family coverage under a high deductible health plan is $8,550.",
    ),
    limit_401k_elective=Figure(
        Decimal("23500"),
        f"IRC §402(g); {_NOTICE}",
        _N24_80,
        "The limitation under section 402(g)(1) on the exclusion for elective deferrals described in section "
        "402(g)(3) ... is increased from $23,000 to $23,500.",
    ),
    limit_401k_catchup_50=Figure(
        Decimal("7500"),
        f"IRC §414(v)(2)(B)(i); {_NOTICE}",
        _N24_80,
        "The limitation under section 414(v)(2)(B)(i) for catch-up contributions ... that generally applies "
        "for individuals aged 50 or over remains $7,500.",
    ),
    limit_401k_catchup_60_63=Figure(
        Decimal("11250"),
        f"IRC §414(v)(2)(E)(i) (SECURE 2.0 §109); {_NOTICE}",
        _N24_80,
        "The limitation under section 414(v)(2)(E)(i) for catch-up contributions ... that applies for "
        "individuals who attain age 60, 61, 62, or 63 in 2025 is $11,250.",
    ),
    limit_simple_ira=Figure(
        Decimal("16500"),
        f"IRC §408(p)(2)(E); {_NOTICE}",
        _N24_80,
        "The limitation under section 408(p)(2)(E)(i)(III) that generally applies to salary reduction "
        "contributions under a SIMPLE retirement account or elective contributions under a SIMPLE 401(k) plan "
        "is increased from $16,000 to $16,500.",
    ),
    hsa_catchup_55=Figure(
        Decimal("1000"),
        "IRC §223(b)(3)(B) (statutory, not indexed); IRS Publication 969 (2025)",
        _P969,
        "If you are an eligible individual who is age 55 or older at the end of your tax year, your "
        "contribution limit is increased by $1,000.",
    ),
    limit_simple_catchup_50=Figure(
        Decimal("3500"),
        f"IRC §414(v)(2)(B)(ii); {_NOTICE}",
        _N24_80,
        "The limitation under section 414(v)(2)(B)(ii) for catch-up contributions to an applicable employer "
        "plan described in section 401(k)(11) or section 408(p) that generally applies for individuals aged 50 "
        "or over remains $3,500.",
    ),
    limit_simple_catchup_60_63=Figure(
        Decimal("5250"),
        f"IRC §414(v)(2)(E)(ii) (SECURE 2.0 §109); {_NOTICE}",
        _N24_80,
        "The limitation under section 414(v)(2)(E)(ii) for catch-up contributions to an applicable employer "
        "plan described in section 401(k)(11) or section 408(p) that applies for individuals who attain age "
        "60, 61, 62, or 63 in 2025 is $5,250.",
    ),
    catchup_source=(
        "IRC §223(b)(3)(B) (HSA age-55 catch-up, $1,000, statutory); "
        f"IRC §414(v) and {_NOTICE} (SIMPLE catch-up $3,500; age 60-63 $5,250)"
    ),
    source=f"{_NOTICE} (retirement limits); SSA 2025 wage base ({_PUB15}); {_RP} (HSA)",
    verified_by=(
        "Read from the IRS sources cited per figure on 2026-12-05 (Sprint 860). "
        "Practitioner sign-off: see the tax-year table's sign-off record."
    ),
)

FORM_1099: tuple[ThresholdFigure, ...] = (
    ThresholdFigure(
        "1099-NEC",
        1,
        "Nonemployee compensation",
        Figure(
            Decimal("600"),
            f"IRC §6041A(a); {_MEC}",
            _I1099MEC,
            "Enter nonemployee compensation (NEC) of $600 or more.",
        ),
    ),
    ThresholdFigure("1099-MISC", 1, "Rents", Figure(Decimal("600"), f"IRC §6041(a); {_MEC}", _I1099MEC, _MISC_600)),
    ThresholdFigure(
        "1099-MISC",
        2,
        "Royalties",
        Figure(
            Decimal("10"),
            f"IRC §6050N; {_MEC}",
            _I1099MEC,
            "At least $10 in royalties (see the instructions for box 2)",
        ),
    ),
    ThresholdFigure(
        "1099-MISC", 3, "Other income", Figure(Decimal("600"), f"IRC §6041(a); {_MEC}", _I1099MEC, _MISC_600)
    ),
    ThresholdFigure(
        "1099-MISC",
        6,
        "Medical and health care payments",
        Figure(Decimal("600"), f"IRC §6041(a); {_MEC}", _I1099MEC, _MISC_600),
    ),
    ThresholdFigure(
        "1099-MISC",
        10,
        "Gross proceeds paid to an attorney",
        Figure(Decimal("600"), f"IRC §6045(f); {_MEC}", _I1099MEC, _MISC_600),
    ),
    ThresholdFigure(
        "1099-INT",
        1,
        "Interest paid by a bank, broker, insurer or similar payer, or on publicly offered or registered debt",
        Figure(
            Decimal("10"),
            f"IRC §6049; {_INT}",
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
            Decimal("600"),
            f"IRC §6041(a); {_INT}",
            _I1099INT,
            "(or at least $600 of interest paid in the course of your trade or business described in the instructions "
            "for Box 1. Interest Income, later)",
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
    sources_read_on=date(2026, 12, 5),
    sign_offs={
        "w2_reconciliation": _SIGN_OFF,
        "form_1099": _SIGN_OFF,
    },
)
