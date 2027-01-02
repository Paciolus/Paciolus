"""`SESSION_STATE.md` must state each current fact once.

`AGENTS.md` names this file as the first thing a new session reads, so a
contradiction in it is read as context before anything else is. The usual cause
is a string replacement that matches the **prefix** of a sentence, so the
superseded text survives attached to its replacement.

WHY THERE ARE TWO RULES
Two kinds of contradiction occur, and neither rule catches both:

    rule                 repeated clause    second live figure
    duplicate figures    miss               catch
    duplicate fragment   catch              miss

A clause can be repeated verbatim while its *numbers* are legitimately
comparative ("up from 8,989"), so the figures rule reads it as fine. A second
live latency reading repeats no wording. The union is the guard.

A comparable guard — "every version in prose must match its pin" — produces only
false positives, so it is not built.

SCOPE
The figures rule covers the whole file, because a per-line rule cannot see a
contradiction across lines. The historical marker must sit immediately before
its figure, so that one "up from" cannot launder every stale number in the
paragraph.

`runtime` is not checked: the suite can be measured twice, and two runtimes are
two honest observations. Including it would also make the two rules overlap,
which the self-check below refuses.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SESSION_STATE = REPO_ROOT / "SESSION_STATE.md"

# A figure presented as superseded is fine — "up from 8,989", "down from 12 ms".
# A historical value must be marked as historical.
# A figure immediately preceded by one of these is explicitly historical —
# "up from 9.35 ms" is a comparison, not a competing claim. Matched against
# the text just BEFORE each figure rather than anywhere on the line, because
# a marker elsewhere in the sentence must not launder an unrelated stale
# value. Anchored at the end so only an adjacent marker counts.
_SUPERSEDED = re.compile(
    r"(up from|down from|was|previously|before the|earlier|prior|rose from|fell from|from)\s*$",
    re.IGNORECASE,
)
_MARKER_WINDOW = 40

# Metrics that describe the CURRENT state and therefore have exactly one
# true value at a time.
#
# `runtime` is not in this list: the file can legitimately report two suite
# runtimes — one for `-p no:randomly`, one for the nightly's own
# invocation. A runtime is a property of a run, not a fact about the
# project. Latency and test count are facts about the project, and two
# live values of either is a contradiction.
_PATTERNS = {
    "latency": re.compile(r"(\d+(?:\.\d+)?)\s*ms\b"),
    "test count": re.compile(r"\b\d{1,2},\d{3}\b"),
}

_FRAGMENT_WORDS = 6
_WORD = re.compile(r"[A-Za-z0-9,./:~+%-]+")


def _lines() -> list[tuple[int, str]]:
    text = SESSION_STATE.read_text(encoding="utf-8")
    return [(n, line) for n, line in enumerate(text.splitlines(), 1) if line.strip()]


def test_the_session_state_file_is_where_we_think_it_is():
    """A scan of a missing file proves nothing."""
    assert SESSION_STATE.is_file(), f"missing {SESSION_STATE}"
    lines = _lines()
    assert len(lines) > 20, f"only {len(lines)} non-blank lines — this check covers nothing"
    assert any("Backend tests:" in line for _n, line in lines), (
        "no `Backend tests:` line found — either the file changed shape or this check lost its target"
    )


def _unmarked_values(text: str, pattern: re.Pattern[str]) -> set[str]:
    """Distinct matches NOT immediately preceded by a superseded-value marker."""
    found: set[str] = set()
    for match in pattern.finditer(text):
        preceding = text[max(0, match.start() - _MARKER_WINDOW) : match.start()]
        if _SUPERSEDED.search(preceding):
            continue
        found.add(match.group(1) if match.groups() else match.group(0))
    return found


def test_the_file_states_one_live_value_per_metric():
    """27.72 ms and ~9 ms must not both be presented as current.

    **Scoped to the whole file, not to a line.** The two figures can sit on
    separate lines, where a per-line rule could not see the contradiction. The
    defect is "two live values for one metric in the current-state summary",
    which is not a property of a line.

    A second value is fine when marked historical ("up from 9.35 ms"), and the
    marker must sit immediately before the figure so that one comparison
    elsewhere in a paragraph cannot launder an unrelated stale number.
    """
    text = SESSION_STATE.read_text(encoding="utf-8")
    offenders = []
    for label, pattern in _PATTERNS.items():
        values = _unmarked_values(text, pattern)
        if len(values) > 1:
            offenders.append(f"{len(values)} live {label} values: {sorted(values)}")

    assert not offenders, (
        "SESSION_STATE.md states more than one live value for the same metric:\n  "
        + "\n  ".join(offenders)
        + "\n\nIf one supersedes the other, say so immediately before it ('up from X'); otherwise "
        "delete the old one. This file is the first thing a new session reads, so a contradiction "
        "here is absorbed as context before anything else is."
    )


def test_no_line_repeats_a_clause_verbatim():
    """A prefix-matching replacement leaves the old tail attached.

    Six consecutive words appearing twice in one line is not a style a human
    writes on purpose; it is the signature of text concatenated with the
    version it was meant to replace.
    """
    offenders = []
    for lineno, line in _lines():
        words = _WORD.findall(line)
        if len(words) < _FRAGMENT_WORDS * 2:
            continue
        grams = [" ".join(words[i : i + _FRAGMENT_WORDS]) for i in range(len(words) - _FRAGMENT_WORDS + 1)]
        repeated = sorted({g for g in grams if grams.count(g) > 1})
        if repeated:
            offenders.append(f"SESSION_STATE.md:{lineno} repeats {repeated[0]!r}")

    assert not offenders, (
        "lines containing a repeated clause — usually a replacement that matched a prefix and left "
        "the superseded text attached:\n  " + "\n  ".join(offenders)
    )


def test_both_rules_catch_their_respective_historical_defect():
    """The guard against this guard being reassuring rather than useful.

    Each rule is carried by one real defect and blind to the other. If a
    future simplification collapses them into one, this fails and says why.
    """
    defect_194 = (
        "**Backend tests:** **9,094 passed / 0 failed** (11m29s, clean tree, measured after the "
        "last merge). Up from 8,989 at session start; +105 across the four new guard suites. "
        "(11m23s, clean tree, run after the last merge with nothing else touching the tree). "
        "Up from 8,989 at session start; +42 from the two new guards."
    )
    defect_196 = (
        "**Production:** healthy throughout, including after the deploy. DB latency moved 9.35 to "
        "27.72 ms, consistent with a cold pool. /health/ready reports status healthy, DB ~9 ms, "
        "rate_limit_storage redis not degraded; paciolus.com returns 200."
    )

    def flags_figures(line: str) -> bool:
        return any(len(_unmarked_values(line, p)) > 1 for p in _PATTERNS.values())

    def flags_fragment(line: str) -> bool:
        words = _WORD.findall(line)
        grams = [" ".join(words[i : i + _FRAGMENT_WORDS]) for i in range(len(words) - _FRAGMENT_WORDS + 1)]
        return any(grams.count(g) > 1 for g in grams)

    assert flags_fragment(defect_194), "the duplicate-clause rule no longer catches the PR #194 defect"
    assert not flags_figures(defect_194), (
        "the figures rule now also catches #194 — pleasant, but the docstring's claim that the two "
        "rules are disjoint is then wrong and should be corrected rather than left misleading"
    )
    assert flags_figures(defect_196), "the duplicate-figure rule no longer catches the PR #196 defect"
    assert not flags_fragment(defect_196), (
        "the fragment rule now also catches #196 — update the docstring rather than leaving a claim "
        "that measurement no longer supports"
    )
