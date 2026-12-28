"""The published sample reports are what the product prints today (pre-launch order 27).

``generate_sample_reports.py`` builds each sample from a synthetic file through the product's own
route, export request and memo generator. These tests rebuild the samples and compare them with the
files in the repository, so a changed engine, memo or application version cannot leave an old sample
on the website. When one fails: run ``python generate_sample_reports.py --images`` in ``backend/``,
read what changed, and commit the files. Every sentence on the website about a sample must still be
true of the new file.

The wording and name rules read the committed files. The first test proves that those files are the
generated text, so the rules hold for the script's output, not its source.
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import re

import pytest
from pypdf import PdfReader

import generate_sample_reports as generator
import sample_report_data as data
from generate_sample_reports import IMAGE_RECORD, IMAGES, IMAGES_DIR, PUBLIC_DIR, SAMPLES, SAMPLES_DIR
from tests.test_memo_banned_phrases import _hits
from tests.test_memo_boundary_phrasing import DENY_PATTERNS

logging.getLogger("pypdf").setLevel(logging.ERROR)

FIX = "run `python generate_sample_reports.py --images` in backend/ and check what changed"
NAMES = [s.filename for s in SAMPLES]


def _pages(pdf: bytes) -> list[str]:
    return [page.extract_text() or "" for page in PdfReader(io.BytesIO(pdf)).pages]


def _differences(old: bytes, new: bytes) -> str:
    """How two versions of a sample differ in page count or page text; empty when they do not."""
    if old == new:
        return ""
    before, after = _pages(old), _pages(new)
    if len(before) != len(after):
        return f"the file has {len(before)} pages, the product now prints {len(after)}"
    for number, (was, now) in enumerate(zip(before, after, strict=True), 1):
        if was != now:
            lines = zip(was.splitlines() + [""], now.splitlines() + [""], strict=False)
            pair = next(((a, b) for a, b in lines if a != b), ("", "(lines added or removed)"))
            return f"page {number}: the file says {pair[0]!r}, the product now prints {pair[1]!r}"
    return ""


def test_committed_samples_are_what_the_product_prints_today():
    built = generator.build_samples()
    stale = {}
    for name in NAMES:
        path = SAMPLES_DIR / name
        difference = _differences(path.read_bytes(), built[name]) if path.is_file() else "the file is missing"
        if difference:
            stale[name] = difference
    assert not stale, f"Out-of-date samples; {FIX}:\n" + "\n".join(f"  {n}: {d}" for n, d in stale.items())


@pytest.mark.slow
def test_two_runs_print_the_same_text():
    first, second = generator.build_samples(), generator.build_samples()
    assert {n: _differences(first[n], second[n]) for n in NAMES} == dict.fromkeys(NAMES, "")


def test_no_sample_is_left_over():
    assert sorted(p.name for p in SAMPLES_DIR.glob("*.pdf")) == sorted(NAMES)
    assert sorted(p.name for p in PUBLIC_DIR.glob("*.pdf")) == sorted(s.public for s in SAMPLES if s.public)


@pytest.mark.parametrize("sample", [s for s in SAMPLES if s.public], ids=lambda s: s.filename)
def test_public_copy_is_the_same_file(sample):
    same = (PUBLIC_DIR / sample.public).read_bytes() == (SAMPLES_DIR / sample.filename).read_bytes()
    assert same, f"{sample.public} is not a copy of {sample.filename}; {FIX}"


@pytest.mark.parametrize("image", IMAGES, ids=lambda i: i.name)
def test_memo_image_shows_the_committed_page(image):
    """The image record names the page each image was drawn from; that page must not have changed."""
    record = json.loads(IMAGE_RECORD.read_text(encoding="utf-8"))[image.name]
    assert (record["sample"], record["page"]) == (image.sample, image.page)
    page = generator.page_digest((SAMPLES_DIR / image.sample).read_bytes(), image.page)
    assert page == record["page_sha256"], f"{image.name} shows an old page {image.page} of {image.sample}; {FIX}"
    for extension in ("png", "webp"):
        drawn = hashlib.sha256((IMAGES_DIR / f"{image.name}.{extension}").read_bytes()).hexdigest()
        assert drawn == record[f"{extension}_sha256"], f"{image.name}.{extension} was not drawn by the script; {FIX}"


# ─── Wording and names ───

# Text the rules would hit that is allowed. The generators carry the same exceptions.
_ALLOWED = (
    # The anomaly summary says what it is not, cites AS 1305 by its title and leaves the class to the firm.
    "It does not constitute an audit opinion, internal control assessment, or management letter per ISA 265/PCAOB AS "
    "1305. Classification of these items as deficiencies, significant deficiencies, or material weaknesses is a matter "
    "of auditor judgment",
    "Communications About Control Deficiencies",
    "Communicating Deficiencies in Internal Control",  # the title of ISA 265 / AU-C 265
    "Classification of these items (e.g., deficiency, exception, inquiry) is a matter of auditor judgment",
    # Known wording defects in the methodology appendix (setting labels of the revenue and AR tools).
    # The samples print what the product prints; remove these two when the labels are corrected.
    "High severity from 2 missing-field findings",
    "Largest items listed for each finding",
)

# Every company in the synthetic files has one of these words in its name.
_INVENTED = ("Example", "Sample", "Demo", "Placeholder", "Fictional", "Specimen", "Imaginary", "Invented", "Mock",
             "Test Pattern", "Dummy", "Pretend")  # fmt: skip
_COMPANY = re.compile(r"(?:[A-Z][\w&'-]*,? ){1,4}(?:Inc|LLC|Ltd|Limited|Corp|Corporation|LLP|PLC|GmbH|N\.A\.)(?!\w)")


@pytest.mark.parametrize("name", NAMES)
def test_sample_follows_the_memo_wording_rules(name):
    text = " ".join("\n".join(_pages((SAMPLES_DIR / name).read_bytes())).split())
    for allowed in _ALLOWED:
        text = text.replace(allowed, "")
    hits = _hits(text) + [f"{m.group(0)!r}: {why}" for rx, why in DENY_PATTERNS for m in rx.finditer(text)]
    assert not hits, f"{name}:\n" + "\n".join(hits)


@pytest.mark.parametrize("name", NAMES)
def test_sample_names_only_the_fictional_company(name):
    text = " ".join("\n".join(_pages((SAMPLES_DIR / name).read_bytes())).split())
    assert "Example Company, Inc." in text
    others = {m.group(0) for m in _COMPANY.finditer(text) if not any(word in m.group(0) for word in _INVENTED)}
    assert not others, f"{name} names {sorted(others)}"
    for old in ("meridian", "first national"):  # names earlier samples used
        assert old not in text.lower()


def test_the_synthetic_files_name_only_invented_companies():
    names = [v[0] for v in data._VENDORS] + data.CUSTOMERS
    assert not [n for n in names if not n.startswith(_INVENTED)]
