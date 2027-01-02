#!/usr/bin/env python3
"""Check a tax year's statutory figures against their IRS sources.

A checker, not a feeder (CEO-agreed design): it reads the published documents,
extracts each figure with the sentence it came from, and compares the result
with ``backend/tax_tables/ty<year>.py``. It never writes a table: a person
copies figures into the year's file and a practitioner signs off
(``docs/runbooks/annual-tax-tables.md``).

Two modes:

* ``--year Y`` — read one year's figures from that year's documents (IRS Tax
  Topic 751 or Publication 15, the retirement-limits notice, the HSA revenue
  procedure, the inflation revenue procedure for the indexed 1099 threshold,
  Publication 969, the 1099 instructions) and compare with ``ty<Y>.py`` if it
  exists. Used to propose the next year's table.
* ``--check-built-in`` — for every year in ``tax_tables.TABLES``, read each
  figure from the very URL its table cites (the link users see) and compare.
  A mismatch or an unreadable figure fails the run. The weekly workflow runs it,
  so a closed year (2025) is checked as well as the newest. A figure that is set
  anew each year must cite a versioned document: a
  live web page such as Tax Topic 751 moves on to next year's figure, so a
  citation to one fails the run even while it still matches.

It never guesses. A figure that cannot be read cleanly is reported as missing,
naming the document, and the script exits 1.

Usage::

    python scripts/fetch_tax_tables.py --year 2028 --notice-url URL --hsa-url URL \\
        [--threshold-url URL] [--p15-url URL] [--report report.md] [--json out.json]
    python scripts/fetch_tax_tables.py --check-built-in [--report check.md]

Exit codes: 0 every figure read and matching any existing table; 1 a figure
could not be read, or a yearly figure cites a live web page; 2 every figure read, but some differ from the table.
"""

from __future__ import annotations

import argparse
import html
import io
import json
import re
import sys
import urllib.request
from dataclasses import asdict, dataclass
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

TT751 = "https://www.irs.gov/taxtopics/tc751"
P969 = "https://www.irs.gov/publications/p969"
I1099MEC = "https://www.irs.gov/instructions/i1099mec"
I1099INT = "https://www.irs.gov/instructions/i1099int"

# Per-year documents for ``--year``: the notice and the HSA revenue procedure
# get a new number every year; a closed year reads the archived editions
# (``None`` turns a default source off). ``--check-built-in`` reads the URLs the
# tables cite instead.
KNOWN_SOURCES: dict[int, dict[str, str | None]] = {
    2025: {
        "tt751": None,  # states only the current year
        "p15": "https://www.irs.gov/pub/irs-prior/p15--2025.pdf",
        "notice": "https://www.irs.gov/pub/irs-drop/n-24-80.pdf",
        "hsa": "https://www.irs.gov/pub/irs-drop/rp-24-25.pdf",
        "p969": "https://www.irs.gov/pub/irs-prior/p969--2025.pdf",
        "i1099mec": "https://www.irs.gov/pub/irs-prior/i1099mec--2025.pdf",
        "i1099int": "https://www.irs.gov/pub/irs-prior/i1099int--2024.pdf",
    },
    2026: {
        "notice": "https://www.irs.gov/pub/irs-drop/n-25-67.pdf",
        "hsa": "https://www.irs.gov/pub/irs-drop/rp-25-19.pdf",
    },
    2027: {
        "tt751": None,  # moves on to 2028 in October 2027
        "p15": "https://www.irs.gov/pub/irs-prior/p15--2027.pdf",
        "notice": "https://www.irs.gov/pub/irs-drop/n-26-66.pdf",
        "hsa": "https://www.irs.gov/pub/irs-drop/rp-26-24.pdf",
        # The indexed 1099 threshold: the instructions keep stating the 2026 figure.
        "threshold": "https://www.irs.gov/pub/irs-drop/rp-26-35.pdf",
        "p15_nec": "https://www.irs.gov/pub/irs-prior/p15--2027.pdf",
    },
}

# From this year the $2,000 threshold is indexed, and the continuous-use 1099
# instructions do not state the new figure. An indexed box is then read only from
# the yearly revenue procedure and Publication 15, never from the instructions.
FIRST_INDEXED_1099_YEAR = 2027

_AMOUNT = r"\$(?P<v>[\d,]+(?:\.\d+)?)"
_PERCENT = r"(?P<v>\d+(?:\.\d+)?)%"
# "is increased from $X to $Y", "increases from $X to $Y", "remains $Y", or (a new limit) "is $Y".
_NOTICE_TAIL = r".{0,400}?\b(?:increase[sd] from \$[\d,]+ to|remains|is) " + _AMOUNT
_SEC = r"(?:section|§)\s*"
# Within one "At least $X in: ..." list, without running into the next "At least".
_SAME_LIST = r"(?:(?!At least).){0,900}?"


@dataclass(frozen=True)
class Spec:
    key: str  # field in W2Figures, or "1099-MISC box 1" etc.
    document: str  # tt751 | p15 | notice | hsa | p969 | i1099mec | i1099int | threshold | p15_nec
    pattern: str  # regex with a ``v`` group; ``{year}`` is substituted
    percent: bool = False


SPECS: tuple[Spec, ...] = (
    # IRS Tax Topic 751 (the current year only).
    Spec("ss_wage_base", "tt751", r"For earnings in {year}, this base limit is " + _AMOUNT),
    Spec("ss_rate", "tt751", r"tax rate for Social Security is " + _PERCENT, percent=True),
    Spec("medicare_rate", "tt751", r"rate for Medicare is " + _PERCENT, percent=True),
    Spec("additional_medicare_rate", "tt751", r"withholding the " + _PERCENT + r" Additional Medicare", percent=True),
    Spec("additional_medicare_threshold", "tt751", r"in excess of " + _AMOUNT + r" in a calendar year"),
    # IRS Publication 15 for the year (a closed year cites its archived edition).
    Spec("ss_wage_base", "p15", r"[Ss]ocial security wage base limit is " + _AMOUNT),
    Spec("ss_rate", "p15", r"For {year}, the social security tax rate is " + _PERCENT, percent=True),
    Spec("medicare_rate", "p15", r"The tax rate for Medicare is " + _PERCENT, percent=True),
    Spec(
        "additional_medicare_rate",
        "p15",
        r"you must withhold a " + _PERCENT + r" Additional Medicare T ?ax from wages",
        percent=True,
    ),
    Spec(
        "additional_medicare_threshold",
        "p15",
        r"withhold a [\d.]+% Additional Medicare T ?ax from wages you pay to an employee in excess of " + _AMOUNT,
    ),
    # The retirement-limits notice.
    Spec("limit_401k_elective", "notice", _SEC + r"402\(g\)\(1\) on the exclusion" + _NOTICE_TAIL),
    Spec("limit_401k_catchup_50", "notice", _SEC + r"414\(v\)\(2\)\(B\)\(i\) for catch-up" + _NOTICE_TAIL),
    Spec("limit_401k_catchup_60_63", "notice", _SEC + r"414\(v\)\(2\)\(E\)\(i\) for catch-up" + _NOTICE_TAIL),
    Spec("limit_simple_ira", "notice", _SEC + r"408\(p\)\(2\)\(E\)\(i\)\(III\)" + _NOTICE_TAIL),
    Spec(
        "limit_simple_catchup_50",
        "notice",
        _SEC + r"414\(v\)\(2\)\(B\)\(ii\) for catch-up contributions to an applicable employer plan described in "
        r"section 401\(k\)\(11\) or section 408\(p\) that generally applies" + _NOTICE_TAIL,
    ),
    Spec("limit_simple_catchup_60_63", "notice", _SEC + r"414\(v\)\(2\)\(E\)\(ii\) for catch-up" + _NOTICE_TAIL),
    # The HSA revenue procedure.
    Spec(
        "hsa_self_only",
        "hsa",
        r"For calendar year {year}, the annual limitation on deductions under (?:section|\W{0,3})\s*223\(b\)\(2\)\(A\)"
        r".{0,120}?is " + _AMOUNT,
    ),
    Spec("hsa_family", "hsa", r"223\(b\)\(2\)\(B\) for an individual with family coverage.{0,80}?is " + _AMOUNT),
    # IRS Publication 969 (the statutory HSA catch-up, restated every edition).
    Spec(
        "hsa_catchup_55",
        "p969",
        r"age 55 or older at the end of your tax year, your contribution limit is increased by " + _AMOUNT,
    ),
    # Instructions for Forms 1099-MISC and 1099-NEC (web-page or PDF wording).
    Spec("1099-NEC box 1", "i1099mec", r"Enter nonemployee compensation \(NEC\) of " + _AMOUNT + " or more"),
    Spec("1099-MISC box 1", "i1099mec", r"At least " + _AMOUNT + r" in: (?:1\. )?Rents ?\( ?box 1 ?\)"),
    Spec("1099-MISC box 2", "i1099mec", r"At least " + _AMOUNT + r" in royalties"),
    Spec(
        "1099-MISC box 3",
        "i1099mec",
        r"At least " + _AMOUNT + r" in: " + _SAME_LIST + r"Other income payments ?\( ?box 3",
    ),
    Spec(
        "1099-MISC box 6",
        "i1099mec",
        r"At least " + _AMOUNT + r" in: " + _SAME_LIST + r"[Mm]edical and health care payments ?\( ?box 6",
    ),
    Spec(
        "1099-MISC box 10",
        "i1099mec",
        r"At least " + _AMOUNT + r" in(?:: " + _SAME_LIST + r"| )[Gg]ross proceeds paid to an attorney",
    ),
    # The indexed 1099 threshold (from 2027): the yearly inflation revenue procedure, and Publication 15.
    *(
        Spec(
            f"1099-MISC box {box}",
            "threshold",
            r"For payments made in calendar year {year}, the reporting threshold for payments described in "
            r"\W{0,3}\s*6041\(a\) is " + _AMOUNT,
        )
        for box in (1, 3, 6)
    ),
    Spec(
        "1099-INT box 1, trade or business",
        "threshold",
        r"For payments made in calendar year {year}, the reporting threshold for payments described in "
        r"\W{0,3}\s*6041\(a\) is " + _AMOUNT,
    ),
    Spec(
        "1099-NEC box 1",
        "p15_nec",
        r"Form 1099 ?-NEC, Nonemployee Compensation, to report payments of \$[\d,]+ or more made in \d{4} \("
        + _AMOUNT
        + r" or more for payments made in {year}\)",
    ),
    # Instructions for Forms 1099-INT and 1099-OID.
    Spec("1099-INT box 1", "i1099int", r"reportable in boxes 1, 3, or 8 of at least " + _AMOUNT),
    Spec(
        "1099-INT box 1, trade or business",
        "i1099int",
        r"at least " + _AMOUNT + r" of interest paid in the course of your trade or business",
    ),
)

KEYS: tuple[str, ...] = tuple(dict.fromkeys(spec.key for spec in SPECS))

# Figures set anew each year (key -> first tax year it is indexed). Their citation
# must name a document that cannot move on to the next year (``is_versioned``).
# Statutory figures that do not change (the 6.2% and 1.45% rates, the $200,000
# Additional Medicare threshold, the $1,000 HSA catch-up, the $10 thresholds)
# may cite a live page: the next year's page states the same figure.
INDEXED_FROM: dict[str, int] = {
    "ss_wage_base": 0,
    "limit_401k_elective": 0,
    "limit_401k_catchup_50": 0,
    "limit_401k_catchup_60_63": 0,
    "limit_simple_ira": 0,
    "limit_simple_catchup_50": 0,
    "limit_simple_catchup_60_63": 0,
    "hsa_self_only": 0,
    "hsa_family": 0,
    # IRC §6041(a) $2,000 threshold, adjusted for inflation from calendar year 2027.
    "1099-NEC box 1": FIRST_INDEXED_1099_YEAR,
    "1099-MISC box 1": FIRST_INDEXED_1099_YEAR,
    "1099-MISC box 3": FIRST_INDEXED_1099_YEAR,
    "1099-MISC box 6": FIRST_INDEXED_1099_YEAR,
    "1099-INT box 1, trade or business": FIRST_INDEXED_1099_YEAR,
}

# A numbered IRS notice or revenue procedure (irs-drop/n-25-67.pdf) never changes.
_NUMBERED_DROP = re.compile(r"/irs-drop/[a-z]+-\d{2}-\d+\.pdf$", re.IGNORECASE)


def is_versioned(url: str, year: int) -> bool:
    """A source that keeps stating this year's figure: an archived edition naming the year or a numbered document.

    ``irs-prior/p15--2026.pdf`` names its year; ``irs-drop/n-25-67.pdf`` is a
    numbered notice. ``taxtopics/tc751``, ``publications/p969`` and
    ``irs-pdf/p15.pdf`` are always the current edition, so they are not.
    """
    if _NUMBERED_DROP.search(url):
        return True
    return re.search(rf"(?<!\d){year}(?!\d)", url) is not None and "/irs-pdf/" not in url


def needs_versioned_source(key: str, year: int) -> bool:
    first = INDEXED_FROM.get(key)
    return first is not None and year >= first


def specs_for(key: str, year: int) -> list[Spec]:
    """The reading rules for one figure in one year.

    An indexed 1099 threshold is never read from the continuous-use instructions:
    they go on stating the figure of the year they were written for.
    """
    specs = [s for s in SPECS if s.key == key]
    if INDEXED_FROM.get(key) == FIRST_INDEXED_1099_YEAR:
        indexed = year >= FIRST_INDEXED_1099_YEAR
        specs = [s for s in specs if (s.document not in ("i1099mec", "i1099int")) == indexed]
    return specs


# Stated in the statute (IRC §223(b)(3)(B)); used by ``--year`` only when no
# Publication 969 source is configured.
STATUTORY = {"hsa_catchup_55": Decimal("1000")}


@dataclass
class Found:
    key: str
    value: str | None
    document: str
    url: str
    excerpt: str
    problem: str = ""


def html_to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
    raw = re.sub(r"<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(raw)).strip()


def pdf_to_text(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    return re.sub(r"\s+", " ", " ".join(page.extract_text() or "" for page in reader.pages)).strip()


@lru_cache(maxsize=None)  # one document is read for several figures, and by both modes
def fetch_text(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; tax-table-check)"})
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 (fixed https URLs)
        data = response.read()
    if url.lower().endswith(".pdf") or data[:4] == b"%PDF":
        return pdf_to_text(data)
    return html_to_text(data.decode("utf-8", errors="replace"))


def _sentence_around(text: str, start: int, end: int) -> str:
    left = text.rfind(". ", 0, start)
    right = text.find(". ", end)
    return text[left + 2 if left >= 0 else max(0, start - 200) : right + 1 if right >= 0 else end + 200].strip()


def _normalise(raw: str, percent: bool) -> str:
    value = Decimal(raw.replace(",", ""))
    if percent:
        value = value / 100
    return format(value.normalize(), "f")


def extract(spec: Spec, text: str, year: int, url: str) -> Found:
    return extract_any([spec], text, year, url)


def extract_any(specs: list[Spec], text: str, year: int, url: str) -> Found:
    """Read one figure with any of its patterns; two different values are ambiguous, never picked."""
    key, document = specs[0].key, specs[0].document
    matches = []
    for spec in specs:
        pattern = spec.pattern.replace("{year}", str(year))
        matches += [(m, spec) for m in re.finditer(pattern, text)]
    if not matches:
        return Found(key, None, document, url, "", f"not found in {document} ({url})")
    values = {_normalise(m.group("v"), spec.percent) for m, spec in matches}
    first, first_spec = matches[0]
    excerpt = _sentence_around(text, first.start(), first.end())
    if len(values) > 1:
        return Found(key, None, first_spec.document, url, excerpt, f"ambiguous in {document}: {sorted(values)}")
    return Found(key, values.pop(), first_spec.document, url, excerpt)


def is_draft(text: str) -> bool:
    """A draft IRS document is stamped DRAFT (in capitals) or "draft as of".

    Every final IRS PDF carries the proof stamp "Draft Ok to Print" in its
    header, so a case-insensitive "draft" would flag them all.
    """
    head = text[:3000]
    return bool(re.search(r"\bDRAFT\b", head) or re.search(r"\bdraft as of\b", head, re.IGNORECASE))


def table_values(year: int) -> dict[str, str] | None:
    import tax_tables

    table = tax_tables.TABLES.get(year)
    if table is None:
        return None
    values: dict[str, str] = {}
    if table.w2 is not None:
        values.update({k: format(f.value.normalize(), "f") for k, f in table.w2.figures().items()})
    for item in table.form_1099 or ():
        values[item.key] = format(item.amount.value.normalize(), "f")
    return values


def _compare(year: int, found: list[Found], drafts: list[str], unversioned: list[str] | None = None) -> dict:
    existing, prior = table_values(year), table_values(year - 1)
    differs = []
    if existing is not None:
        for f in found:
            if f.value is not None and f.key in existing and Decimal(existing[f.key]) != Decimal(f.value):
                differs.append(f"{f.key}: table {existing[f.key]}, source {f.value}")
    return {
        "year": year,
        "figures": [asdict(f) for f in found],
        "prior": prior or {},
        "existing": existing,
        "missing": [f"{f.key}: {f.problem}" for f in found if f.value is None],
        "differs": differs,
        "draft_documents": drafts,
        "unversioned": unversioned or [],
    }


def run(year: int, sources: dict[str, str | None], texts: dict[str, str] | None = None) -> dict:
    """Read every figure from the year's documents. ``texts`` (document → text) skips the network, for tests."""
    texts = dict(texts or {})
    found: list[Found] = []
    drafts: list[str] = []
    for document in sorted({s.document for s in SPECS}):
        url = sources.get(document)
        if document not in texts:
            if not url:
                texts[document] = ""
                continue
            try:
                texts[document] = fetch_text(url)
            except Exception as exc:  # noqa: BLE001 — reported, never swallowed
                texts[document] = ""
                found.append(Found(f"<{document}>", None, document, url, "", f"could not read {url}: {exc}"))
                continue
        if is_draft(texts[document]):
            drafts.append(document)
    for key in KEYS:
        specs = specs_for(key, year)
        configured = [s for s in specs if texts.get(s.document)]
        if not configured:
            if key in STATUTORY and not any(sources.get(s.document) for s in specs):
                found.append(Found(key, format(STATUTORY[key], "f"), "statute", "IRC §223(b)(3)(B)", "statutory"))
                continue
            spec = next((s for s in specs if sources.get(s.document)), specs[0])
            url = sources.get(spec.document) or ""
            problem = "source not configured — pass its URL" if not url else f"no text from {url}"
            found.append(Found(key, None, spec.document, url, "", problem))
            continue
        document = configured[0].document
        same_document = [s for s in configured if s.document == document]
        found.append(extract_any(same_document, texts[document], year, sources.get(document) or ""))
    return _compare(year, found, drafts)


def check_table(year: int, texts_by_url: dict[str, str] | None = None) -> dict:
    """Read each figure of a built-in year from the URL its table cites, and compare.

    This checks exactly what users are shown: the link next to each figure.
    ``texts_by_url`` (URL → text) skips the network, for tests.
    """
    import tax_tables

    table = tax_tables.TABLES[year]
    cited: list[tuple[str, str]] = []
    if table.w2 is not None:
        cited += [(key, figure.source_url) for key, figure in table.w2.figures().items()]
    cited += [(item.key, item.amount.source_url) for item in table.form_1099 or ()]

    unversioned = [
        f"{key}: cites {url}, a page that moves on to the next year; cite the {year} edition "
        "(irs-prior/...--<year>.pdf) or a numbered notice"
        for key, url in cited
        if needs_versioned_source(key, year) and not is_versioned(url, year)
    ]

    texts = dict(texts_by_url or {})
    unreadable: dict[str, str] = {}
    found: list[Found] = []
    drafts: list[str] = []
    for key, url in cited:
        if url not in texts and url not in unreadable:
            try:
                texts[url] = fetch_text(url)
            except Exception as exc:  # noqa: BLE001 — reported, never swallowed
                unreadable[url] = f"could not read {url}: {exc}"
            else:
                if is_draft(texts[url]):
                    drafts.append(url)
        if url in unreadable or not texts.get(url):
            found.append(Found(key, None, "cited source", url, "", unreadable.get(url, f"no text from {url}")))
            continue
        specs = specs_for(key, year)
        if not specs:
            found.append(Found(key, None, "cited source", url, "", "no reading rule for this figure"))
            continue
        read = extract_any(specs, texts[url], year, url)
        read.document = "cited source"
        found.append(read)
    return _compare(year, found, drafts, unversioned)


def report_markdown(result: dict) -> str:
    year = result["year"]
    lines = [f"## Tax year {year}: figures read from the sources", ""]
    if result["missing"]:
        lines += ["**Could not read:**", *[f"- {m}" for m in result["missing"]], ""]
    if result["differs"]:
        lines += [f"**Differs from `ty{year}.py`:**", *[f"- {d}" for d in result["differs"]], ""]
    if result.get("unversioned"):
        lines += ["**Cites a live web page for a yearly figure:**", *[f"- {u}" for u in result["unversioned"]], ""]
    if result["draft_documents"]:
        lines += [f"**Draft documents** (keep `sources_final=False`): {', '.join(result['draft_documents'])}", ""]
    if result["existing"] is None:
        lines += [f"No `backend/tax_tables/ty{year}.py` yet: these are the proposed figures.", ""]
    lines += ["| Figure | Source value | Prior year | Document | Sentence |", "|---|---|---|---|---|"]
    for f in result["figures"]:
        value = f["value"] if f["value"] is not None else "—"
        prior = result["prior"].get(f["key"], "")
        excerpt = (f["excerpt"] or f["problem"]).replace("|", "\\|")[:300]
        lines.append(f"| `{f['key']}` | {value} | {prior} | [{f['document']}]({f['url']}) | {excerpt} |")
    lines += [
        "",
        "Next: a person updates the year's table from the sources, runs the Sprint 860 tests, and gets the "
        "practitioner sign-off (docs/runbooks/annual-tax-tables.md). This script never edits a table.",
    ]
    return "\n".join(lines) + "\n"


def built_in_years() -> list[int]:
    import tax_tables

    return sorted(tax_tables.TABLES)


def exit_code(results: list[dict]) -> int:
    if any(r["missing"] or r.get("unversioned") for r in results):
        return 1
    if any(r["differs"] for r in results):
        return 2
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--year", type=int)
    mode.add_argument(
        "--check-built-in",
        action="store_true",
        help="check every built-in year against the URLs its table cites",
    )
    parser.add_argument("--notice-url")
    parser.add_argument("--hsa-url")
    parser.add_argument("--threshold-url", help="the yearly inflation revenue procedure (1099 threshold)")
    parser.add_argument("--p15-url", help="Publication 15 for the year (wage base, 1099-NEC threshold)")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)

    if args.check_built_in:
        results = [check_table(year) for year in built_in_years()]
        header = "# Built-in tax tables, each figure read from the URL its table cites\n\n"
    else:
        sources: dict[str, str | None] = {
            "tt751": TT751,
            "p969": P969,
            "i1099mec": I1099MEC,
            "i1099int": I1099INT,
            **KNOWN_SOURCES.get(args.year, {}),
        }
        if args.notice_url:
            sources["notice"] = args.notice_url
        if args.hsa_url:
            sources["hsa"] = args.hsa_url
        if args.threshold_url:
            sources["threshold"] = args.threshold_url
        if args.p15_url:
            sources["p15"] = sources["p15_nec"] = args.p15_url
        results = [run(args.year, sources)]
        header = ""
    markdown = header + "\n".join(report_markdown(r) for r in results)
    if args.report:
        args.report.write_text(markdown, encoding="utf-8")
    if args.json:
        payload = results if args.check_built_in else results[0]
        args.json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(markdown)
    return exit_code(results)


if __name__ == "__main__":
    sys.exit(main())
