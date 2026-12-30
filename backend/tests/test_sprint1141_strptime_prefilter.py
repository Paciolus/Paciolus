"""Sprint 1141: date parsing skips formats a string cannot match, with the same answers.

strptime keeps only a few compiled formats and empties that cache when it
overflows, so trying 22 formats in turn rebuilt a pattern on almost every call.
On Python 3.15 the 100k-row journal entry run took 38 s in CI (limit 30 s).
``strptime_first`` checks each format's own strptime pattern first. These tests
hold it to the old loop's answer on every format, in both orders, and on text
that parses under none.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta

import pytest

from services.audit.je_testing.analysis import _TIME_FORMATS, _extract_time_uncached
from shared.parsing_helpers import DEFAULT_DATE_FORMATS, _strptime_pattern, parse_date, strptime_first


def _old_loop(value, formats):
    """The loop strptime_first replaced, verbatim apart from the return value."""
    for fmt in formats:
        try:
            return datetime.strptime(value.strip(), fmt)
        except (ValueError, AttributeError):
            continue
    return None


def _samples():
    rng = random.Random(1141)
    start = datetime(1999, 1, 1)
    values = []
    for _ in range(120):
        moment = start + timedelta(seconds=rng.randint(0, 40 * 365 * 86400), microseconds=rng.randint(0, 999_999))
        for fmt in DEFAULT_DATE_FORMATS + _TIME_FORMATS:
            text = moment.strftime(fmt)
            values.append(text)
            values.append(f"  {text} ")
            values.append(text.lower())
            values.append(text.replace("/0", "/").lstrip("0"))  # no zero padding
            values.append(text + "x")  # unconverted data remains
    values += ["", " ", "13/13/2025", "2025-02-30", "31/04/2025 10:00:00", "garbage", "2025-1-5", "1/5/25", "20250105"]
    values += [
        "99/99/9999 99:99:99",
        "2025-01-05T10:00:00+0000",
        "Jan 5, 2025",
        "JAN 5, 2025",
        "05 Jan 2025",
        "5-jan-2025",
    ]
    return values


@pytest.mark.parametrize("formats", [DEFAULT_DATE_FORMATS, tuple(reversed(DEFAULT_DATE_FORMATS)), _TIME_FORMATS])
def test_same_answer_as_trying_every_format(formats):
    for value in _samples():
        assert strptime_first(value, formats) == _old_loop(value, formats), value


def test_public_parsers_unchanged():
    for value in _samples():
        old = _old_loop(value, DEFAULT_DATE_FORMATS)
        assert parse_date(value) == (old.date() if old else None), value
        old_time = _old_loop(value, _TIME_FORMATS)
        expected = (old_time.hour, old_time.minute, old_time.second) if old_time else None
        assert _extract_time_uncached(value) == expected, value


def test_non_text_is_none():
    for value in (None, 20250105, 3.5, b"2025-01-05"):
        assert strptime_first(value, DEFAULT_DATE_FORMATS) is None


def test_number_only_formats_are_prechecked_and_locale_formats_are_not():
    for fmt in DEFAULT_DATE_FORMATS + _TIME_FORMATS:
        locale_dependent = any(d in fmt for d in ("%b", "%B", "%p"))
        assert (_strptime_pattern(fmt) is None) is locale_dependent, fmt
