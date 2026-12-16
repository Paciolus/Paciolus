"""Sprint 860: the tax-table fetcher reads figures with their sentences, never guesses.

Offline: the documents are short passages in the wording the 2026 sources use
(checked live against the IRS pages on 2026-11-24, when every 2026 figure read
matched ``tax_tables/ty2026.py``).
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import fetch_tax_tables as fetch  # noqa: E402  (path manipulation above)

TT751 = (
    "Social Security and Medicare withholding rates The current tax rate for Social Security is 6.2% for the "
    "employer and 6.2% for the employee, or 12.4% total. The current rate for Medicare is 1.45% for the employer "
    "and 1.45% for the employee, or 2.9% total. Employers are responsible for withholding the 0.9% Additional "
    "Medicare tax on an individual's wages paid in excess of $200,000 in a calendar year, without regard to "
    "filing status. For earnings in 2026, this base limit is $184,500. Refer to Publication 15."
)
NOTICE = (
    "The limitation under section 402(g)(1) on the exclusion for elective deferrals described in section "
    "402(g)(3) is increased from $23,500 to $24,500. The limitation under section 414(v)(2)(B)(i) for catch-up "
    "contributions to an applicable employer plan other than a plan described in section 401(k)(11) or section "
    "408(p) that generally applies for individuals aged 50 or over is increased from $7,500 to $8,000. The "
    "limitation under section 414(v)(2)(E)(i) for catch-up contributions to an applicable employer plan other "
    "than a plan described in section 401(k)(11) or section 408(p) that applies for individuals who attain 2 age "
    "60, 61, 62, or 63 in 2026 remains $11,250. The limitation under section 408(p)(2)(E)(i)(III) that generally "
    "applies to salary reduction contributions under a SIMPLE retirement account is increased from $16,500 to "
    "$17,000. The limitation for certain of those accounts under section 408(p)(2)(E)(i)(I) or (II) is increased "
    "from $17,600 to $18,100. The limitation under section 414(v)(2)(B)(ii) for catch-up contributions to an "
    "applicable employer plan described in section 401(k)(11) or section 408(p) that generally applies for "
    "individuals aged 50 or over is increased from $3,500 to $4,000. The limitation under section "
    "414(v)(2)(E)(ii) for catch-up contributions to an applicable employer plan described in section 401(k)(11) "
    "or section 408(p) that applies for individuals who attain age 60, 61, 62, or 63 in 2026 remains $5,250."
)
HSA = (
    "For calendar year 2026, the annual limitation on deductions under § 223(b)(2)(A) for an individual with "
    "self-only coverage under a high - 2 - deductible health plan is $4,400. For calendar year 2026, the annual "
    "limitation on deductions under § 223(b)(2)(B) for an individual with family coverage under a high deductible "
    "health plan is $8,750."
)
MEC = (
    "Enter nonemployee compensation (NEC) of $2,000 or more. At least $10 in royalties (see the instructions for "
    "box 2). At least $2,000 in: Rents ( box 1 ); Prizes and awards ( box 3 ); Other income payments ( box 3 ); "
    "Medical and health care payments ( box 6 ). At least $600 in gross proceeds paid to an attorney ( box 10 )."
)
INT = "To whom you paid amounts reportable in boxes 1, 3, or 8 of at least $10."

TEXTS = {"tt751": TT751, "notice": NOTICE, "hsa": HSA, "i1099mec": MEC, "i1099int": INT}
SOURCES = {doc: f"https://example.test/{doc}" for doc in TEXTS}


def _values(result: dict) -> dict[str, str | None]:
    return {f["key"]: f["value"] for f in result["figures"]}


def test_reads_every_2026_figure_and_matches_the_table():
    result = fetch.run(2026, SOURCES, texts=TEXTS)
    assert result["missing"] == []
    assert result["differs"] == []
    values = _values(result)
    assert values["ss_wage_base"] == "184500"
    assert values["ss_rate"] == "0.062"
    assert values["limit_simple_ira"] == "17000"  # not the $18,100 higher-limit figure
    assert values["limit_simple_catchup_50"] == "4000"
    assert values["1099-MISC box 6"] == "2000"
    assert values["1099-MISC box 10"] == "600"


def test_each_figure_carries_its_sentence():
    result = fetch.run(2026, SOURCES, texts=TEXTS)
    wage = next(f for f in result["figures"] if f["key"] == "ss_wage_base")
    assert wage["excerpt"] == "For earnings in 2026, this base limit is $184,500."


def test_a_figure_it_cannot_read_is_reported_naming_the_document():
    texts = {**TEXTS, "hsa": "This revenue procedure has no figures."}
    result = fetch.run(2026, SOURCES, texts=texts)
    assert any(m.startswith("hsa_self_only: not found in hsa") for m in result["missing"])
    assert fetch.main  # exit code 1 path is `missing`


def test_wrong_year_is_not_read_as_this_year():
    result = fetch.run(2027, SOURCES, texts=TEXTS)
    assert any(m.startswith("ss_wage_base:") for m in result["missing"])


def test_an_unconfigured_source_is_reported_not_skipped():
    sources = {**SOURCES, "notice": None}
    texts = {k: v for k, v in TEXTS.items() if k != "notice"}
    result = fetch.run(2026, sources, texts=texts)
    assert any("limit_401k_elective: source not configured" in m for m in result["missing"])


def test_a_differing_figure_is_reported():
    texts = {**TEXTS, "tt751": TT751.replace("$184,500", "$190,000")}
    result = fetch.run(2026, SOURCES, texts=texts)
    assert result["differs"] == ["ss_wage_base: table 184500, source 190000"]


def test_two_different_values_are_ambiguous_not_picked():
    texts = {**TEXTS, "i1099int": INT + " Elsewhere: reportable in boxes 1, 3, or 8 of at least $600."}
    result = fetch.run(2026, SOURCES, texts=texts)
    assert any(m.startswith("1099-INT box 1: ambiguous") for m in result["missing"])


def test_draft_documents_are_flagged():
    texts = {**TEXTS, "i1099mec": "DRAFT — not for filing. " + MEC}
    assert fetch.run(2026, SOURCES, texts=texts)["draft_documents"] == ["i1099mec"]


def test_report_lists_figures_with_prior_year():
    markdown = fetch.report_markdown(fetch.run(2026, SOURCES, texts=TEXTS))
    assert "| `ss_wage_base` | 184500 | 176100 |" in markdown


# --- 2026-12-05: the weekly check covers every built-in year --------------------

P969_TEXT = (
    "Additional contribution. If you are an eligible individual who is age 55 or older at the end of your tax "
    "year, your contribution limit is increased by $1,000."
)

P15_2026_TEXT = "Social security and Medicare tax for 2026. The social security wage base limit is $184,500."

_DOCUMENT_OF_2026_URL = {
    "https://www.irs.gov/taxtopics/tc751": "tt751",
    "https://www.irs.gov/pub/irs-prior/p15--2026.pdf": "p15",
    "https://www.irs.gov/pub/irs-drop/n-25-67.pdf": "notice",
    "https://www.irs.gov/pub/irs-drop/rp-25-19.pdf": "hsa",
    "https://www.irs.gov/publications/p969": "p969",
    "https://www.irs.gov/instructions/i1099mec": "i1099mec",
    "https://www.irs.gov/instructions/i1099int": "i1099int",
}


def _texts_by_cited_url() -> dict[str, str]:
    """The fixture documents, keyed by the URL each 2026 figure cites."""
    import tax_tables

    table = tax_tables.TABLES[2026]
    assert table.w2 is not None and table.form_1099 is not None
    urls = {f.source_url for f in table.w2.figures().values()} | {i.amount.source_url for i in table.form_1099}
    assert urls <= set(_DOCUMENT_OF_2026_URL), sorted(urls - set(_DOCUMENT_OF_2026_URL))
    by_document = {**TEXTS, "p969": P969_TEXT, "p15": P15_2026_TEXT}
    return {url: by_document[_DOCUMENT_OF_2026_URL[url]] for url in urls}


def test_check_reads_each_figure_from_the_url_its_table_cites():
    result = fetch.check_table(2026, _texts_by_cited_url())
    assert result["missing"] == []
    assert result["differs"] == []
    assert len(result["figures"]) == 21


def test_check_reports_a_cited_source_that_now_says_something_else():
    texts = _texts_by_cited_url()
    texts["https://www.irs.gov/instructions/i1099mec"] = MEC.replace("(NEC) of $2,000", "(NEC) of $2,100")
    result = fetch.check_table(2026, texts)
    assert result["differs"] == ["1099-NEC box 1: table 2000, source 2100"]
    assert fetch.exit_code([result]) == 2


def test_check_reports_an_unreadable_source_rather_than_skipping_it():
    texts = {url: "" for url in _texts_by_cited_url()}
    result = fetch.check_table(2026, texts)
    assert len(result["missing"]) == 21
    assert fetch.exit_code([result]) == 1


def test_check_built_in_covers_every_year_in_the_tables(monkeypatch):
    import tax_tables

    checked: list[int] = []

    def fake_check(year, texts_by_url=None):
        checked.append(year)
        return {
            "year": year,
            "figures": [],
            "prior": {},
            "existing": {},
            "missing": [],
            "differs": [],
            "draft_documents": [],
        }

    monkeypatch.setattr(fetch, "check_table", fake_check)
    assert fetch.main(["--check-built-in"]) == 0
    assert checked == sorted(tax_tables.TABLES)
    assert {2025, 2026} <= set(checked)


def test_the_irs_proof_stamp_is_not_a_draft():
    assert not fetch.is_draft("Userid: CPM Schema: instrx Draft Ok to Print AH XSL/XML Fileid: 1099-nec")
    assert fetch.is_draft("DRAFT — not for filing.")
    assert fetch.is_draft("Instructions ... draft as of September 2, 2026")


def test_2025_pdf_wording_is_read():
    """The archived 2025 PDFs word the 1099-MISC list differently from the 2026 web page."""
    mec = (
        "File Form 1099-MISC for each person. At least $10 in royalties (see the instructions for box 2). "
        "At least $600 in: 1. Rents (box 1); 2. Prizes and awards, including certain non-government grants "
        "(box 3); 3. Other income payments (box 3); 6. Medical and health care payments (box 6); 8. Gross "
        "proceeds paid to an attorney (box 10) (see Payments to attorneys, later). Box 1. Nonemployee "
        "Compensation Enter nonemployee compensation (NEC) of $600 or more."
    )
    result = fetch.run(2025, {"i1099mec": "https://example.test/mec"}, texts={"i1099mec": mec})
    values = _values(result)
    for key in ("1099-MISC box 1", "1099-MISC box 3", "1099-MISC box 6", "1099-MISC box 10", "1099-NEC box 1"):
        assert values[key] == "600", key
    assert values["1099-MISC box 2"] == "10"


# --- Sprint 971 (council O-10): yearly figures cite a versioned document --------


def test_the_2026_wage_base_cites_the_archived_2026_publication_15():
    import tax_tables

    wage = tax_tables.TABLES[2026].w2.ss_wage_base  # type: ignore[union-attr]
    assert wage.source_url == "https://www.irs.gov/pub/irs-prior/p15--2026.pdf"
    assert wage.value == 184500


def test_tax_topic_751_now_stating_2027_no_longer_breaks_the_2026_check():
    """The #454 failure: the live page moved on to 2027; the 2026 base no longer depends on it."""
    texts = _texts_by_cited_url()
    texts["https://www.irs.gov/taxtopics/tc751"] = TT751.replace(
        "For earnings in 2026, this base limit is $184,500.", "For earnings in 2027, this base limit is $192,300."
    )
    result = fetch.check_table(2026, texts)
    assert result["missing"] == [] and result["differs"] == [] and result["unversioned"] == []
    assert fetch.exit_code([result]) == 0


def test_a_yearly_figure_citing_a_live_page_fails_even_while_it_matches(monkeypatch):
    import dataclasses

    import tax_tables

    table = tax_tables.TABLES[2026]
    assert table.w2 is not None
    live = dataclasses.replace(table.w2.ss_wage_base, source_url="https://www.irs.gov/taxtopics/tc751")
    patched = dataclasses.replace(table, w2=dataclasses.replace(table.w2, ss_wage_base=live))
    monkeypatch.setitem(tax_tables.TABLES, 2026, patched)

    result = fetch.check_table(2026, _texts_by_cited_url())
    assert result["missing"] == [] and result["differs"] == []
    assert len(result["unversioned"]) == 1 and result["unversioned"][0].startswith("ss_wage_base: cites")
    assert fetch.exit_code([result]) == 1
    assert "live web page for a yearly figure" in fetch.report_markdown(result)


def test_what_counts_as_a_versioned_source():
    assert fetch.is_versioned("https://www.irs.gov/pub/irs-prior/p15--2026.pdf", 2026)
    assert fetch.is_versioned("https://www.irs.gov/pub/irs-drop/n-25-67.pdf", 2026)
    assert fetch.is_versioned("https://www.irs.gov/pub/irs-drop/rp-25-19.pdf", 2026)
    assert not fetch.is_versioned("https://www.irs.gov/taxtopics/tc751", 2026)
    assert not fetch.is_versioned("https://www.irs.gov/publications/p969", 2026)
    assert not fetch.is_versioned("https://www.irs.gov/pub/irs-pdf/p15.pdf", 2026)
    assert not fetch.is_versioned("https://www.irs.gov/pub/irs-prior/p15--2025.pdf", 2026)


def test_statutory_figures_may_cite_a_live_page_and_1099_thresholds_are_yearly_from_2027():
    assert not fetch.needs_versioned_source("ss_rate", 2026)
    assert not fetch.needs_versioned_source("additional_medicare_threshold", 2026)
    assert not fetch.needs_versioned_source("1099-NEC box 1", 2026)
    assert fetch.needs_versioned_source("1099-NEC box 1", 2027)
    assert fetch.needs_versioned_source("ss_wage_base", 2025)
    assert fetch.needs_versioned_source("hsa_family", 2026)


def test_every_built_in_yearly_figure_cites_a_versioned_source():
    import tax_tables

    for year, table in tax_tables.TABLES.items():
        cited = [(k, f.source_url) for k, f in (table.w2.figures().items() if table.w2 else [])]
        cited += [(i.key, i.amount.source_url) for i in table.form_1099 or ()]
        for key, url in cited:
            if fetch.needs_versioned_source(key, year):
                assert fetch.is_versioned(url, year), f"{year} {key}: {url}"
