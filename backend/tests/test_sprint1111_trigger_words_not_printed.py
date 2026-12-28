"""Sprint 1111 (pre-launch order 43): trigger words are not printed as examples of a list.

Owner 2026-12-27. Public pages withhold examples from the four lists that flag possible concealment
(journal entry keywords, AP keywords, suspense and related-party words); lists that only sort or
classify keep theirs. Memos are shared with the party that was tested, so their descriptions and
procedures withhold every list the methodology record withholds.

The words come from the engines' own lists, so a word added to a list is covered at once. A finding
that names the word an entry matched is a result and is not read here: only literal text is.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from shared.follow_up_procedures import PROCEDURES
from shared.methodology_specs import SPECS

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parent
CONTENT = REPO / "frontend" / "src" / "content"

# ─────────────────────────── The lists' words ───────────────────────────


def _items(tool: str, key: str) -> list[str]:
    spec = SPECS[tool]
    for rule in spec.fixed_rules:
        if rule.key == key:
            assert rule.shown, f"{tool}.{key} is not withheld"
            return [str(i) for i in rule.read().split("; ")]
    assert key in {s.field for s in spec.settings if s.withheld_as}, f"{tool}.{key} is not withheld"
    return [str(i) for i in getattr(spec.config_cls(), key)]


def _withheld_keys(tool: str) -> list[str]:
    spec = SPECS[tool]
    return [r.key for r in spec.fixed_rules if r.shown] + [s.field for s in spec.settings if s.withheld_as]


def _words(tool: str, *keys: str) -> frozenset[str]:
    """The lists' plain words: weights dropped, simple patterns read as the words they match."""
    words: set[str] = set()
    for key in keys:
        for item in _items(tool, key):
            item = re.sub(r"\s*=.*$|\s+[\d.]+$", "", item.lower())
            item = re.sub(r"\\s[*+]|\[\\s-\][*+]", " ", item)
            item = re.sub(r"\\b|[\^$]", "", item)
            group = re.fullmatch(r"\(([^()]*(?:\([^()]*\)\?[^()]*)*)\)", item)
            for word in group.group(1).split("|") if group else [item]:
                word = re.sub(r"\((\w+)\)\?|(\w)\?", "", word).strip()
                if re.fullmatch(r"[a-z0-9][a-z0-9 /&'.-]+", word):
                    words.add(word)
    return frozenset(words)


CONCEALMENT = {
    "journal entry keywords": _words("journal_entry_testing", "keywords"),
    "AP keywords": _words("ap_testing", "keywords"),
    "suspense words": _words("trial_balance", "suspense_words"),
    # Of the word-pair patterns only the people count: the other half is "loan", "note", "payable".
    "related-party words": _words("trial_balance", "related_party_words", "related_party_patterns")
    - {"loan", "note", "advance", "due to", "due from", "receivable", "payable"},
}

# What the checks themselves are called ("Suspense and clearing accounts"). They count as an example
# only when the text introduces or quotes them as one.
CHECK_NAMES = frozenset({"suspense", "clearing", "related party", "related-party", "intercompany", "nsf", "returned"})

# ─────────────────────────── Finding a word printed as an example ───────────────────────────

_MARKED = re.compile(
    r"(?:\bfor example|\bfor instance|\be\.g\.,?|\bsuch as|\bwords like|\bincluding|\bcontaining|\bnamely)\s+([^.;:()]+)",
    re.IGNORECASE,
)
_IN_PARENTHESES = re.compile(r"\(([^()]+)\)")
_QUOTED = re.compile(r"[\"“]([^\"“”]{2,40})[\"”]")
_SPLIT = re.compile(r",|/|;|\bor\b|\band\b|&")
_RUN = re.compile(r"[\w.'-]+(?:(?:, (?:or |and )?|/| or | and )[\w.'-]+)+")
_LEAD = re.compile(r"^(?:for example|e\.g\.,?|such as|the|an?)\s+")
_TRAIL = re.compile(r"\s+(?:accounts?|entries|entry|names?|words?|balances?|items?|payments?)\b.*$")


def _as_item(text: str) -> str:
    text = _LEAD.sub("", text.strip(" \t\n\"'“”‘’.,").lower())
    return _TRAIL.sub("", text)


def _known(item: str, words: frozenset[str]) -> bool:
    return bool(item) and (item in words or item.rstrip("s") in words or f"{item}s" in words)


def printed_examples(text: str, words: frozenset[str]) -> list[str]:
    """The listed words ``text`` prints as an example: after "such as", in quotes, in brackets, or two
    or more in one run ("returns and allowances", "returns/allowances")."""
    text = " ".join(text.replace("\\'", "'").split())
    found: set[str] = set()
    for pattern in (_MARKED, _QUOTED):
        for m in pattern.finditer(text):
            found |= {i for i in map(_as_item, _SPLIT.split(m.group(1))) if _known(i, words)}
    for m in _IN_PARENTHESES.finditer(text):
        found |= {i for i in map(_as_item, _SPLIT.split(m.group(1))) if _known(i, words) and i not in CHECK_NAMES}
    for m in _RUN.finditer(text):
        items = {i for i in map(_as_item, _SPLIT.split(m.group(0))) if _known(i, words) and i not in CHECK_NAMES}
        found |= items if len(items) >= 2 else set()
    # A list entry that is itself a pair ("returns and allowances").
    found |= {w for w in words if " and " in w and re.search(rf"\b{re.escape(w)}\b", text, re.IGNORECASE)}
    return sorted(found)


OLD_TEXT = [
    ("journal entry keywords", "a weighted keyword list (for example manual adjustment, override, reversal, dummy)"),
    ("AP keywords", "a weighted keyword list (e.g. petty cash, void reissue, manual check, override, rush)"),
    ("suspense words", "match weighted keywords (for example suspense, clearing, to be allocated)"),
    ("suspense words", 'Accounts with names such as "suspense" that still carry a balance.'),
    ("related-party words", "indicate related-party activity (for example officer, shareholder, related party)"),
    ("related-party words", "point to related parties, such as officer or shareholder accounts, so"),
    ("AP keywords", 'Descriptions with words such as "petty cash", "manual check", "override" or "rush".'),
]


@pytest.mark.parametrize(("name", "text"), OLD_TEXT)
def test_the_scan_finds_the_wording_that_was_removed(name, text):
    assert printed_examples(text, CONCEALMENT[name])


def test_the_scan_leaves_a_general_description_alone():
    text = "Scores each description against a fixed list of weighted keywords associated with management override."
    for words in CONCEALMENT.values():
        assert printed_examples(text, words) == []


# ─────────────────────────── Public pages ───────────────────────────

# Text that shares a word with one of the four lists and is not an example of it. Each has to be
# found still: a line that is gone has to leave this table too.
PUBLIC_ALLOWED = {
    "marked as contra-revenue by keyword (": "contra-revenue words: a list that only sorts",
    "(credit memos, reversals or data-entry errors)": "what a negative AR invoice can be",
    "such as credit memos or reversals.": "what a negative AR invoice can be",
    "(no letters, placeholder names)": "the shape of a name, not a word looked for",
    "whole-word intercompany phrases (": "intercompany phrases: a list that only sorts",
    'phrases such as "due from"': "intercompany phrases: a list that only sorts",
    "Entry type (manual / system)": "the values of an upload column",
    "structural COA checks (duplicates": "the names of the chart-of-accounts checks",
    "Paciolus LLC, its officers, directors": "the Terms' indemnity clause",
}


def _public_files() -> list[Path]:
    src = REPO / "frontend" / "src"
    files = [
        *CONTENT.rglob("*.ts"),
        *(src / "app" / "(marketing)").rglob("*.tsx"),
        *(src / "components" / "marketing").rglob("*.tsx"),
        *(src / "components" / "toolGuide").rglob("*.tsx"),
        *(src / "data").glob("*.ts"),
        *(src / "domain").glob("*.ts"),
        *(REPO / "docs" / "07-user-facing").glob("*.md"),
        REPO / "README.md",
    ]
    # Generated files hold catalog names and policy text written elsewhere.
    return [f for f in files if ".generated." not in f.name and ".test." not in f.name]


def _passages(path: Path) -> list[str]:
    """One passage a line; JSX prose runs over lines, so a page is also read paragraph by paragraph."""
    text = path.read_text(encoding="utf-8")
    passages = text.splitlines()
    if path.suffix in {".tsx", ".md"}:
        passages += re.split(r"\n\s*\n|</(?:p|li|td|h\d)>", text)
    return passages


def test_public_pages_give_no_examples_from_the_four_lists():
    files = _public_files()
    assert {"methodology-sources.ts", "journal-entry-testing.ts", "ap-testing.ts", "trial-balance.ts"} <= {
        f.name for f in files
    }
    problems, used = [], set()
    for path in files:
        for passage in _passages(path):
            found = {name: hit for name, words in CONCEALMENT.items() if (hit := printed_examples(passage, words))}
            if not found:
                continue
            allowed = {a for a in PUBLIC_ALLOWED if a in passage}
            used |= allowed
            if not allowed:
                problems.append(f"{path.name}: {found} in {' '.join(passage.split())[:200]}")
    assert not problems, "\n".join(problems)
    assert used == set(PUBLIC_ALLOWED)


# The lines about the four checks carry none of the lists' words at all, except these.
FOUR_CHECKS = {
    "T13 Suspicious Keywords": ("journal entry keywords", {"override"}),  # "management override", ISA 240's term
    "AP-T13 Suspicious Descriptions": ("AP keywords", set()),
    "Suspense and clearing accounts": ("suspense words", {"suspense", "clearing", "clearing account"}),
    "Related-party accounts": ("related-party words", {"related party", "related-party"}),
}


@pytest.mark.parametrize("check", sorted(FOUR_CHECKS))
def test_the_four_checks_are_described_without_their_words(check):
    name, own = FOUR_CHECKS[check]
    lines = []
    source = (CONTENT / "methodology-sources.ts").read_text(encoding="utf-8")
    lines += re.findall(rf"test: '{re.escape(check)}',\s*rule: '([^\n]*)',\n", source)
    for guide in (CONTENT / "tool-guides").glob("*.ts"):
        lines += re.findall(rf"^\s*'{re.escape(check)}': '([^\n]*)',$", guide.read_text(encoding="utf-8"), re.MULTILINE)
    assert len(lines) == 2, f"{check}: expected its methodology rule and its guide line, found {len(lines)}"
    for line in lines:
        printed = {w for w in CONCEALMENT[name] if re.search(rf"\b{re.escape(w)}s?\b", line.lower())}
        assert printed <= own, line


# ─────────────────────────── Memos ───────────────────────────

# Every module that writes text a memo prints: the generators, and the engines whose own test
# descriptions and notes are printed where the memo has none.
MEMO_MODULES: dict[str, tuple[str, ...]] = {
    "journal_entry_testing": ("je_testing_memo_generator.py", "services/audit/je_testing/analysis.py"),
    "ap_testing": ("ap_testing_memo_generator.py", "services/audit/ap_testing/analysis.py"),
    "payroll_testing": ("payroll_testing_memo_generator.py", "services/audit/payroll_testing/analysis.py"),
    "revenue_testing": ("revenue_testing_memo_generator.py", "services/audit/revenue_testing/analysis.py"),
    "ar_aging": ("ar_aging_memo_generator.py", "services/audit/ar_aging/analysis.py"),
    "fixed_asset_testing": (
        "fixed_asset_testing_memo_generator.py",
        "services/audit/fixed_asset_testing/analysis.py",
    ),
    "bank_reconciliation": ("bank_reconciliation_memo_generator.py", "bank_reconciliation.py"),
    "multi_period": ("multi_period_memo_generator.py", "multi_period_comparison.py"),
    "trial_balance": (
        "pdf/sections/diagnostic.py",
        "shared/tb_diagnostic_constants.py",
        "accrual_completeness_memo.py",
        "expense_category_memo.py",
        "population_profile_memo.py",
        "preflight_memo_generator.py",
        "preflight_engine.py",
        "flux_expectations_memo.py",
        "anomaly_summary_generator.py",
        "audit/rules/balance.py",
        "audit/rules/concentration.py",
        "audit/rules/equity.py",
        "audit/rules/relationships.py",
        "audit/rules/rounding.py",
        "audit/rules/suspense.py",
    ),
}

# Literal text that names a word and is not a memo's description of its test, with the reason.
MEMO_ALLOWED = {
    # Shown on the tool's own page only: the memo prints its own description of these two tests
    # (test_the_memo_prints_its_own_text_where_the_engine_names_words).
    "Flags assets with descriptions containing lease-related keywords": "screen only",
    "Flags if returns/allowances exceed": "screen only",
    "Engine accepts contra keywords in EITHER": "a detection contract, read by tests only",
    "for example consulting fees": "a question to ask about a balance, not a word looked for",
    "Cross-reference with Report 05 (": "the name of another report",
}


def _literals(path: Path) -> list[str]:
    """The module's literal strings with a space in them, docstrings left out; an f-string is one text."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    skip: set[int] = set()
    texts: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            skip.add(id(node.value))
        elif isinstance(node, ast.JoinedStr):
            skip |= {id(part) for part in node.values}
            texts.append("".join(p.value if isinstance(p, ast.Constant) else "{}" for p in node.values))
    texts += [
        n.value
        for n in ast.walk(tree)
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip
    ]
    return [t for t in texts if " " in t]


# Lists that sort everyday account names ("rent", "equity", "payroll"): a memo cannot name a balance
# without them, so only the narrower lists are searched for in the trial balance's text.
EVERYDAY = {"classifier_words", "lead_sheet_words", "rounding_names", "related_party_exclusions"}


def _tool_words(tool: str) -> frozenset[str]:
    return _words(tool, *(k for k in _withheld_keys(tool) if tool != "trial_balance" or k not in EVERYDAY))


def test_every_tool_with_a_withheld_list_and_a_memo_is_checked():
    # Segregation of duties and intercompany elimination export a CSV and have no memo.
    with_lists = {t for t in SPECS if _withheld_keys(t)}
    assert with_lists - set(MEMO_MODULES) == {"sod_checker", "intercompany_elimination"}


def test_memo_text_gives_no_examples_from_a_withheld_list():
    problems, used = [], set()
    for tool, modules in MEMO_MODULES.items():
        words = _tool_words(tool)
        assert words
        texts = [(m, t) for m in modules for t in _literals(BACKEND / m)]
        texts += [(f"follow-up {key}", t) for key, variants in PROCEDURES.get(tool, {}).items() for t in variants]
        for where, text in texts:
            hit = printed_examples(text, words)
            allowed = {a for a in MEMO_ALLOWED if a.lower() in text.lower()}
            if hit and allowed:
                used |= allowed
            elif hit:
                problems.append(f"{where}: {hit} in {text[:200]}")
    assert not problems, "\n".join(problems)
    assert used == set(MEMO_ALLOWED)


@pytest.mark.parametrize(
    ("tool", "text"),
    [
        ("bank_reconciliation", "keywords indicating returned items (NSF, RETURN, INSUFFICIENT, R01, R02, CHARGEBACK)"),
        (
            "fixed_asset_testing",
            "keywords suggesting operating or finance leases (lease, ROU, right-of-use, leasehold).",
        ),
        ("revenue_testing", "Flags elevated returns/allowances relative to gross revenue"),
        ("revenue_testing", "obtaining detail of returns and allowances, and"),
        ("trial_balance", "(contra accounts such as accumulated depreciation or sales returns reduce it)"),
        ("trial_balance", "whether it reflects a returns and allowances contra-account, a revenue reversal"),
        ("trial_balance", "COGS-like activity (Cost of Goods Sold / Cost of Sales / Cost of Revenue)"),
    ],
)
def test_the_scan_finds_the_memo_wording_that_was_removed(tool, text):
    assert printed_examples(text, _tool_words(tool))


def test_the_memo_prints_its_own_text_where_the_engine_names_words():
    from fixed_asset_testing_memo_generator import FA_TEST_DESCRIPTIONS
    from revenue_testing_memo_generator import REVENUE_TEST_DESCRIPTIONS

    assert FA_TEST_DESCRIPTIONS["lease_indicators"] and REVENUE_TEST_DESCRIPTIONS["contra_revenue_anomalies"]


def test_the_multi_period_basis_names_no_word_it_leaves_out():
    from multi_period_comparison import build_ratio_trends

    basis = build_ratio_trends([], [])["basis"].lower()
    words = {*_items("multi_period", "other_income_words"), *_items("multi_period", "selling_words"), "gains"}
    assert not [w for w in words if re.search(rf"\b{re.escape(w)}\b", basis)]
