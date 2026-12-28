"""Documentation Consistency Guard — Sprint 593.

Stdlib-only static analysis verifying documentation claims match code truth.
Checks tier names, JWT expiration, aggregate and per-tool test counts, and the
published plan prices, seat prices and share-link lifetimes.

Prices and share lifetimes (pre-launch order 29, 29A): the truth is
backend/shared/plans.json, read with the JSON parser. They are compared with the
surfaces a customer reads: the Terms page
(frontend/src/app/(marketing)/terms/page.tsx), the user guide
(docs/07-user-facing/USER_GUIDE.md) and the pricing data
(frontend/src/content/plans.generated.ts and frontend/src/domain/pricing.ts).
A required source that is missing, unreadable or yields no records is itself a
violation, so the check cannot pass by finding nothing. Before 29A this check
searched billing/price_config.py for dictionary literals (prices moved to
plans.json in Sprint 891) and a Terms markdown table (now a pointer to the Terms
page), found nothing, and passed; the share-lifetime parser was never called.
The guard reports mismatches. It never rewrites published or legal text.

Sprint 784 added the tool-count check. Sprint 689 expanded the catalog 12 -> 18 and
Sprint 717 reconciled the frontend ledger, but the prose did not follow: the FastAPI
description shipped "12-Tool Audit Intelligence Suite" for six months, and AGENTS.md,
README.md, PRODUCT_VISION.md, ARCHITECTURE.md and USER_GUIDE.md all still said twelve.
`test_catalog_consistency.py` guards the registry against the frontend ledger; nothing
read documentation.

Correction (Sprint 784c): the Sprint 784 note called that description part of the
**public** OpenAPI schema. It is not. `main.py:250` sets `openapi_url=None` when
`ENV_MODE == "production"`, and `https://paciolus-api.onrender.com/openapi.json` returns
404 — verified against the live service. The description is still worth keeping accurate,
because it ships in the image and is served by every non-production deploy and by /docs
locally, but it was never reachable by a customer.

Usage:
    python -m guards.doc_consistency_guard          # from backend/
    python guards/doc_consistency_guard.py          # from backend/

Exit codes:
    0 — all checks pass
    1 — one or more violations found
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

# Documents whose aggregate tool counts must match the registry (Sprint 784).
# Deliberately excluded: docs/archive/** (incl. COHESION_REMEDIATION.md), tasks/archive/**
# and CLAUDE.md's era table — all historical records of the 12-tool era.
TOOL_COUNT_DOCS: tuple[str, ...] = (
    "README.md",
    "AGENTS.md",
    "docs/01-product/PRODUCT_VISION.md",
    "docs/02-technical/ARCHITECTURE.md",
    "docs/03-product/REPORT_STANDARDS_SPEC.md",
    "docs/07-user-facing/USER_GUIDE.md",
)


@dataclass
class Violation:
    """A single consistency violation with file/line diagnostic."""

    rule: str
    file: str
    line: int
    message: str
    severity: str = "error"


# ---------------------------------------------------------------------------
# Parsers: extract truth from code
# ---------------------------------------------------------------------------


def _parse_user_tier_enum(backend_root: Path) -> set[str]:
    """Extract tier names from UserTier enum in models.py."""
    models_path = backend_root / "models.py"
    tiers: set[str] = set()
    in_enum = False
    for line in models_path.read_text(encoding="utf-8").splitlines():
        if "class UserTier" in line:
            in_enum = True
            continue
        if in_enum:
            if line.strip() == "" or (not line.startswith(" ") and not line.startswith("\t")):
                if tiers:
                    break
                continue
            m = re.match(r'\s+\w+\s*=\s*["\'](\w+)["\']', line)
            if m:
                tiers.add(m.group(1).lower())
    return tiers


def _parse_jwt_default(backend_root: Path) -> int | None:
    """Extract JWT_EXPIRATION_MINUTES default from config.py."""
    config_path = backend_root / "config.py"
    text = config_path.read_text(encoding="utf-8")
    m = re.search(r'_load_optional\(\s*"JWT_EXPIRATION_MINUTES"\s*,\s*"(\d+)"\s*\)', text)
    if m:
        return int(m.group(1))
    return None


def _parse_marketing_tool_count(backend_root: Path) -> int | None:
    """Count tools flagged is_marketing_audit_tool in tools_registry.py.

    Mirrors `tools_registry.MARKETING_AUDIT_TOOL_COUNT`, which is itself computed
    from that flag. Parsed as text, not imported, because this guard is stdlib-only
    and must run without the project's dependencies installed.

    Note the registry holds 19 entries: 18 audit tools plus Multi-Currency
    Conversion, which carries `is_marketing_audit_tool=False` because it is a
    side-car validation layer rather than a tool in the catalog.
    """
    registry_path = backend_root / "tools_registry.py"
    if not registry_path.exists():
        return None
    text = registry_path.read_text(encoding="utf-8")
    count = len(re.findall(r"is_marketing_audit_tool\s*=\s*True", text))
    return count or None


# ---------------------------------------------------------------------------
# Checkers: verify doc claims match code
# ---------------------------------------------------------------------------


def _check_tier_names_in_doc(
    code_tiers: set[str],
    doc_path: Path,
    doc_rel: str,
) -> list[Violation]:
    """Check that a doc file only references tier names from the code enum."""
    violations: list[Violation] = []
    # Known tier-like words that appear in rate limit tables or pricing tables
    tier_pattern = re.compile(
        r"\*\*(\w+)\*\*",  # Bold markdown: **TierName**
    )
    known_non_tiers = {"anonymous", "data", "tier", "monthly", "annual", "seat", "note"}
    text = doc_path.read_text(encoding="utf-8")
    for i, line in enumerate(text.splitlines(), 1):
        # Only check table rows (lines starting with |)
        if not line.strip().startswith("|"):
            continue
        for m in tier_pattern.finditer(line):
            word = m.group(1).lower()
            if word in known_non_tiers:
                continue
            # Check if this looks like a tier name (simple heuristic: single word, not a header)
            if word in {
                "free",
                "solo",
                "team",
                "organization",
                "professional",
                "enterprise",
                "basic",
                "premium",
                "starter",
            }:
                if word not in code_tiers:
                    violations.append(
                        Violation(
                            rule="tier_name_consistency",
                            file=doc_rel,
                            line=i,
                            message=f'Tier name "{m.group(1)}" not in UserTier enum. Valid tiers: {sorted(code_tiers)}',
                        )
                    )
    return violations


def _check_jwt_expiry_in_doc(
    code_default: int,
    doc_path: Path,
    doc_rel: str,
) -> list[Violation]:
    """Check that JWT expiration claims in docs match config default."""
    violations: list[Violation] = []
    text = doc_path.read_text(encoding="utf-8")
    # Match patterns like "30-minute expiration" or "30 minutes"
    for i, line in enumerate(text.splitlines(), 1):
        for m in re.finditer(r"(\d+)[- ]minute\b", line, re.IGNORECASE):
            claimed = int(m.group(1))
            # Only flag if it's in an auth/JWT context
            context = line.lower()
            if any(kw in context for kw in ("jwt", "access token", "expiration", "expiry")):
                if claimed != code_default:
                    violations.append(
                        Violation(
                            rule="jwt_expiry_consistency",
                            file=doc_rel,
                            line=i,
                            message=f"Doc claims {claimed}-minute JWT expiry, code defaults to {code_default} minutes",
                        )
                    )
    return violations


# Spelled-out numerals that appear in prose tool counts ("Twelve specialized tools").
_NUMBER_WORDS: dict[str, int] = {
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
}

# Catalog-claim phrasings only. Three narrow forms, each verified against the real
# occurrences in TOOL_COUNT_DOCS. A bare "six tools" is NOT a catalog claim — the
# first draft of this check matched "six tools are shown inline" (a true statement
# about the nav bar) and every markdown TOC anchor of the form
# `](#5-tool-3-journal-entry-testing)`, for 13 false positives out of 14.
_TOOL_COUNT_PATTERNS: tuple[re.Pattern[str], ...] = (
    # Compound adjective: "12-tool suite", "18-Tool Audit Intelligence Suite"
    re.compile(r"\b(?P<n>\d{1,2})[-\u2013]tool\b", re.IGNORECASE),
    # "all 18 tools", "all twelve tools"
    re.compile(
        r"\ball\s+(?P<n>\d{1,2}|" + "|".join(_NUMBER_WORDS) + r")\s+tools?\b",
        re.IGNORECASE,
    ),
    # Qualified plural: "18 audit tools", "Twelve specialized tools",
    # "twelve audit diagnostic tools", "Twelve purpose-built tools".
    #
    # Sprint 789b widened this twice, each change driven by a string that was
    # live on a marketing page: the group now repeats `{1,2}` so a stacked pair
    # of adjectives cannot slip between the count and the noun ("all twelve
    # audit diagnostic tools" on /demo), and `purpose-built` joined the list
    # ("Twelve purpose-built tools" in the slideshow).
    #
    # The list stays closed rather than becoming `[a-z-]+`. An open adjective
    # class would flag "the 6 remaining tools" and "7 new tools" — which is the
    # 13-of-14 false-positive rate the original draft of this check had, and is
    # pinned by test_customer_copy_ignores_non_catalog_claims. Only add an
    # adjective here when a real occurrence needs it; `core` was tried and
    # dropped, because "Core tools & exports" carries no count and the
    # alternative would have widened the pattern for nothing.
    re.compile(
        r"\b(?P<n>\d{1,2}|" + "|".join(_NUMBER_WORDS) + r")\s+"
        r"(?:(?:audit|diagnostic|specialized|specialised|testing|purpose-built)\s+){1,2}"
        r"tools?\b",
        re.IGNORECASE,
    ),
)

# A table cell can say just "All 12" while the row label or column header supplies the
# word "Tools" — which is how the tier table in USER_GUIDE.md and the public pricing
# comparison in frontend/src/domain/pricing.ts both survived the first sweep. Matched
# only on lines that also mention tools somewhere, so "All 10 formats" is untouched.
_BARE_ALL_IN_TOOLS_ROW = re.compile(
    r"\ball\s+(?P<n>\d{1,2}|" + "|".join(_NUMBER_WORDS) + r")\b(?!\s+(?:formats?|file))",
    re.IGNORECASE,
)
_ROW_MENTIONS_TOOLS = re.compile(r"\btools?\b", re.IGNORECASE)

# Lines carrying this marker record what was true at a past version (changelogs,
# revision histories, era tables) and keep their numbers.
_HISTORICAL_MARKER = re.compile(r"doc-consistency:\s*historical")

# Markdown link targets and inline code are stripped before matching: a heading
# anchor repeats the heading text, so "## 5. Tool 3: JE Testing" turns into
# "#5-tool-3-je-testing" in every link to it.
_LINK_TARGET = re.compile(r"\]\([^)]*\)")
_INLINE_CODE = re.compile(r"`[^`]*`")


def _strip_noise(line: str) -> str:
    """Remove markdown link targets and inline code spans from a line."""
    return _INLINE_CODE.sub(" ", _LINK_TARGET.sub(" ", line))


def _check_tool_count_in_doc(
    code_count: int,
    doc_path: Path,
    doc_rel: str,
) -> list[Violation]:
    """Check catalog tool-count claims against the registry.

    Skips version-history rows, which describe a past state by design.
    """
    violations: list[Violation] = []
    text = doc_path.read_text(encoding="utf-8", errors="replace")
    for i, raw_line in enumerate(text.splitlines(), 1):
        if _HISTORICAL_MARKER.search(raw_line):
            continue
        # Revision-history rows: "| 3.0 | 2026-02-16 | CTO | Updated for ... 11-tool suite |"
        if re.match(r"\s*\|\s*\d+\.\d+\s*\|\s*\d{4}-\d{2}-\d{2}\s*\|", raw_line):
            continue
        line = _strip_noise(raw_line)
        # Patterns overlap by design — "All 12 tools" matches both the qualified-plural
        # form and the bare "All N" form — so suppress any match that overlaps one
        # already reported on this line, rather than deduping on an exact span.
        reported_spans: list[tuple[int, int]] = []
        patterns = list(_TOOL_COUNT_PATTERNS)
        if _ROW_MENTIONS_TOOLS.search(line):
            patterns.append(_BARE_ALL_IN_TOOLS_ROW)
        for pattern in patterns:
            for m in pattern.finditer(line):
                start, stop = m.span()
                if any(start < prev_stop and prev_start < stop for prev_start, prev_stop in reported_spans):
                    continue
                raw = m.group("n").lower()
                claimed = _NUMBER_WORDS.get(raw)
                if claimed is None:
                    try:
                        claimed = int(raw)
                    except ValueError:
                        continue
                # Below five is a per-tier allowance ("2 tools (TB + Flux)"),
                # never a catalog claim — the catalog has never been that small.
                if claimed < 5 or claimed == code_count:
                    continue
                reported_spans.append((start, stop))
                violations.append(
                    Violation(
                        rule="tool_count_consistency",
                        file=doc_rel,
                        line=i,
                        message=(
                            f"Doc claims {m.group(0).strip()!r}, registry has {code_count} "
                            f"(tools_registry.MARKETING_AUDIT_TOOL_COUNT). Update the prose, or mark the "
                            f"line `<!-- doc-consistency: historical -->` if it records a past version."
                        ),
                    )
                )
    return violations


# The user guide's chapter headings carry each tool's test count, in the form
# "### 6.2 Test Battery (13 Tests)". Mapped to registry slugs by the chapter's
# own tool name, which the heading above it supplies — matching on the slug
# would be wrong, because the guide uses prose names ("AP Payment Testing").
#
# Sprint 784c: six of the seven counts were stale, some by four tests. The
# guide is in TOOL_COUNT_DOCS already, but that check only reads *aggregate*
# catalog claims ("18 diagnostic tools"), so the per-tool numbers drifted
# underneath a gate that was reading the same file.
# Chapter title as written in the guide, exactly. A near-match is not enough:
# the first draft of this table used "AR Aging" against a chapter titled "AR
# Aging Analysis", so that tool silently dropped out and the guard reported five
# of the six genuine stale counts. `test_guide_tool_headings_all_resolve` now
# fails if any entry stops matching a real chapter — a hand-maintained mapping
# needs a test that it still maps, which is the lesson of the per-file allowlist
# this module's Sprint 789b change replaced.
GUIDE_TOOL_HEADINGS: tuple[tuple[str, str], ...] = (
    ("journal_entry_testing", "Journal Entry Testing"),
    ("ap_testing", "AP Payment Testing"),
    ("payroll_testing", "Payroll Testing"),
    ("revenue_testing", "Revenue Testing"),
    ("ar_aging", "AR Aging Analysis"),
    ("fixed_asset_testing", "Fixed Asset Testing"),
    ("inventory_testing", "Inventory Testing"),
)

_GUIDE_CHAPTER = re.compile(r"^##\s+\d+\.\s+Tool\s+\d+:\s+(?P<name>.+?)\s*$")
_GUIDE_BATTERY = re.compile(r"^###\s+[\d.]+\s+Test Battery\s+\((?P<n>\d+)\s+Tests?\)", re.IGNORECASE)
_GUIDE_SECTION = re.compile(r"^###\s")
# Tier sub-headings inside a battery section, in either style the guide uses:
#   **Tier 1 — Structural (6 tests):**
#   **Structural (4 tests):**
#   **Tier 4 — Contract-Aware (4 tests, optional):**
_GUIDE_TIER = re.compile(r"^\*\*(?:Tier\s*\d+\s*[—-]\s*)?[^*(]+\((?P<n>\d+)\s+tests?\b[^)]*\):\*\*", re.IGNORECASE)


def _check_tool_test_counts_in_guide(
    registry_counts: dict[str, int],
    guide_path: Path,
    guide_rel: str,
) -> list[Violation]:
    """Check each chapter's "Test Battery (N Tests)" against the registry.

    Walks the guide in order, tracking which tool chapter is open, so a battery
    heading is attributed to the chapter it sits under rather than to a
    hand-maintained line number.
    """
    if not guide_path.exists() or not registry_counts:
        return []

    by_name = {name.lower(): slug for slug, name in GUIDE_TOOL_HEADINGS}
    violations: list[Violation] = []
    current_slug: str | None = None
    current_name: str | None = None

    # Open battery section, awaiting its tier sub-counts.
    pending: dict[str, object] | None = None

    def close_pending() -> None:
        """Compare the tier sub-counts of the section just ended to its heading.

        Sprint 784c: the heading check alone cannot catch the failure its own
        message warns about — a corrected number above an unchanged list. The
        tier sub-counts are the list's own arithmetic, so summing them catches
        exactly that, and it is the number a reader actually counts against.
        """
        if pending is None:
            return
        tiers: list[int] = pending["tiers"]  # type: ignore[assignment]
        if not tiers:
            return  # a section with no tier sub-headings makes no claim to check
        total = sum(tiers)
        if total == pending["claimed"]:
            return
        violations.append(
            Violation(
                rule="tool_test_count_consistency",
                file=guide_rel,
                line=pending["line"],  # type: ignore[arg-type]
                message=(
                    f"{pending['name']} chapter heading says {pending['claimed']} tests but its tier "
                    f"sub-counts total {total} ({' + '.join(str(t) for t in tiers)}). The heading and "
                    f"the list disagree, so at least one is wrong."
                ),
            )
        )

    for i, line in enumerate(guide_path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if _HISTORICAL_MARKER.search(line):
            continue

        chapter = _GUIDE_CHAPTER.match(line)
        if chapter:
            close_pending()
            pending = None
            current_name = chapter.group("name").strip()
            current_slug = by_name.get(current_name.lower())
            continue

        battery = _GUIDE_BATTERY.match(line)
        if battery and current_slug is not None:
            close_pending()
            claimed = int(battery.group("n"))
            pending = {"claimed": claimed, "line": i, "name": current_name, "tiers": []}

            expected = registry_counts.get(current_slug)
            if expected is not None and claimed != expected:
                violations.append(
                    Violation(
                        rule="tool_test_count_consistency",
                        file=guide_rel,
                        line=i,
                        message=(
                            f"{current_name} chapter claims {claimed} tests, the engine has {expected} "
                            f"(tools_registry test_count for {current_slug!r}). Update the heading **and** "
                            f"the test list beneath it — a corrected number above a short list is still wrong."
                        ),
                    )
                )
            continue

        if pending is not None:
            if _GUIDE_SECTION.match(line):
                close_pending()
                pending = None
                continue
            tier = _GUIDE_TIER.match(line.strip())
            if tier:
                pending["tiers"].append(int(tier.group("n")))  # type: ignore[union-attr]

    close_pending()
    return violations


# Customer-visible code surfaces carrying a tool count. The first version of this
# check covered backend/main.py only, which left the public pricing comparison and the
# demo route's page metadata stale while the gate reported success.
#
# Each entry: (repo-relative path, compiled pattern with an `n` group, why it matters).
#
# Sprint 789b: these two remain because each needs a *bespoke* pattern — a bare
# `'All 18'` table cell, and the digit-only metadata string. Everything else moved to
# the glob scan below, because this hand-maintained list is what let three stale
# strings sit on live pages. Sprint 784 added `demo/layout.tsx` and stopped there, so
# the /demo route's **metadata** was corrected to 18 while the visible page body in
# the sibling `demo/page.tsx` still said "all twelve audit diagnostic tools" — and
# the gate reported ALL CHECKS PASSED. A per-file allowlist only ever guards the files
# someone remembered to add.
CODE_SURFACE_CHECKS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "frontend/src/domain/pricing.ts",
        re.compile(r"'All (?P<n>\d{1,2})'"),
        "the pricing page's plan-comparison table — what a prospect reads before paying",
    ),
    (
        "frontend/src/app/(marketing)/demo/layout.tsx",
        re.compile(r"all (?P<n>\d{1,2}) audit diagnostic tools", re.IGNORECASE),
        "the /demo route's page metadata (search results and social share cards)",
    ),
)


# Globs covering copy a customer can actually read: the marketing route group, the
# marketing components rendered inside it, the upgrade modal shown at checkout, and the
# two shared gates whose prose states the entitlement. Scanned with the same
# numeral-aware _TOOL_COUNT_PATTERNS the documentation uses, rather than a bespoke
# per-file regex.
#
# The boundary is deliberate and worth stating: **the gate reads what a customer sees.**
# Workspace and tool pages are excluded — they render counts from `tool-ledger.ts` and
# from live `toolRuns.length`, both already tied to the registry by
# `test_catalog_consistency.py`, so scanning them would only add false-positive surface
# (`{toolRuns.length}/18 tools`). Code comments inside the scanned files are *not*
# excluded: a comment saying "all 18 tools" is a claim a future editor will trust.
CUSTOMER_COPY_GLOBS: tuple[str, ...] = (
    "frontend/src/app/(marketing)/**/*.tsx",
    "frontend/src/components/marketing/**/*.tsx",
    "frontend/src/components/billing/UpgradeModal.tsx",
    "frontend/src/components/shared/UpgradeGate.tsx",
    "frontend/src/components/shared/GuestCTA.tsx",
)


def _claimed_count(raw: str) -> int | None:
    """Resolve a matched count, spelled-out or numeric. None if unparseable."""
    lowered = raw.lower()
    if lowered in _NUMBER_WORDS:
        return _NUMBER_WORDS[lowered]
    return int(lowered) if lowered.isdigit() else None


def _check_code_surfaces(code_count: int, project_root: Path) -> list[Violation]:
    """Check customer-visible tool counts outside the documentation tree."""
    violations: list[Violation] = []
    for rel, pattern, why in CODE_SURFACE_CHECKS:
        path = project_root / rel
        if not path.exists():
            continue
        for i, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if _HISTORICAL_MARKER.search(line):
                continue
            for m in pattern.finditer(line):
                claimed = int(m.group("n"))
                if claimed < 5 or claimed == code_count:
                    continue
                violations.append(
                    Violation(
                        rule="tool_count_consistency",
                        file=rel,
                        line=i,
                        message=(
                            f"Claims {m.group(0).strip()!r} but the registry has {code_count} "
                            f"(tools_registry.MARKETING_AUDIT_TOOL_COUNT). This is {why}."
                        ),
                    )
                )
    return violations


def _check_customer_copy(code_count: int, project_root: Path) -> list[Violation]:
    """Check tool-count claims in customer-facing frontend copy (Sprint 789b).

    Same patterns as the documentation check, so a claim phrased in prose is caught
    wherever it is written. One finding per line, since several patterns can match the
    same claim.
    """
    violations: list[Violation] = []
    seen: set[tuple[str, int]] = set()

    for glob in CUSTOMER_COPY_GLOBS:
        for path in sorted(project_root.glob(glob)):
            rel = path.relative_to(project_root).as_posix()
            for i, raw_line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if _HISTORICAL_MARKER.search(raw_line):
                    continue
                if (rel, i) in seen:
                    continue
                line = _strip_noise(raw_line)
                # PR #183 review: `finditer`, not `search`. With `search` only the
                # first match per pattern was examined, so a line reading
                # "An 18-tool suite — formerly a 12-tool suite" passed: the first
                # match equalled the registry count, the loop moved to the next
                # pattern, and the stale claim beside it was never checked.
                # `_check_tool_count_in_doc` already iterated; this one did not.
                flagged = False
                for pattern in _TOOL_COUNT_PATTERNS:
                    if flagged:
                        break
                    for match in pattern.finditer(line):
                        claimed = _claimed_count(match.group("n"))
                        if claimed is None or claimed < 5 or claimed == code_count:
                            continue
                        seen.add((rel, i))
                        violations.append(
                            Violation(
                                rule="tool_count_consistency",
                                file=rel,
                                line=i,
                                message=(
                                    f"Customer-facing copy claims {match.group(0).strip()!r} but the "
                                    f"registry has {code_count} "
                                    f"(tools_registry.MARKETING_AUDIT_TOOL_COUNT). Update the copy, or "
                                    f"mark the line `doc-consistency: historical` if it records a past "
                                    f"version."
                                ),
                            )
                        )
                        # One violation per line still: the reader needs the line,
                        # not every phrasing on it.
                        flagged = True
                        break
    return violations


def _parse_tool_test_counts(backend_root: Path) -> dict[str, int]:
    """Extract per-tool automated-test counts from the registry.

    `tools_registry.Tool.test_count` is the single source of truth, already tied
    to the frontend ledger's `testCount` by `tests/test_catalog_consistency.py`.
    Nothing tied it to the user guide — see `_check_tool_test_counts_in_guide`.
    """
    registry = backend_root / "tools_registry.py"
    if not registry.exists():
        return {}

    text = registry.read_text(encoding="utf-8")
    counts: dict[str, int] = {}
    # Each Tool(...) literal spans several lines; pair slug with test_count
    # within the same block.
    for block in re.finditer(r"Tool\(\s*\n(.*?)\n\s*\)", text, re.S):
        body = block.group(1)
        slug = re.search(r'slug="([a-z_0-9]+)"', body)
        count = re.search(r"test_count=(\d+)", body)
        if slug and count:
            counts[slug.group(1)] = int(count.group(1))
    return counts


def _check_api_description(code_count: int, backend_root: Path) -> list[Violation]:
    """Check the FastAPI app description's tool count against the registry.

    Served in the OpenAPI schema and rendered on /docs — but **not** in production,
    where `main.py` sets `openapi_url`, `docs_url` and `redoc_url` to None. So this
    string reaches developers and non-production deploys, not customers; the
    genuinely customer-facing counts are in CUSTOMER_COPY_GLOBS above. Changing it
    also moves scripts/openapi-snapshot.json, which the OpenAPI Schema Drift Check
    gate compares — so regenerate the snapshot in the same commit.
    """
    main_path = backend_root / "main.py"
    if not main_path.exists():
        return []
    violations: list[Violation] = []
    for i, line in enumerate(main_path.read_text(encoding="utf-8").splitlines(), 1):
        m = re.search(r'description\s*=\s*"(?P<n>\d{1,2})-Tool\b', line)
        if not m:
            continue
        claimed = int(m.group("n"))
        if claimed != code_count:
            violations.append(
                Violation(
                    rule="tool_count_consistency",
                    file="backend/main.py",
                    line=i,
                    message=(
                        f"FastAPI description claims {claimed} tools, registry has {code_count} "
                        f"(tools_registry.MARKETING_AUDIT_TOOL_COUNT). This string ships in "
                        f"the OpenAPI schema. Fix it and regenerate scripts/openapi-snapshot.json."
                    ),
                )
            )
    return violations


# ---------------------------------------------------------------------------
# Plan facts: prices, seat prices and share lifetimes (pre-launch order 29, 29A)
# ---------------------------------------------------------------------------

PLANS_JSON = "backend/shared/plans.json"
TERMS_PAGE = "frontend/src/app/(marketing)/terms/page.tsx"
USER_GUIDE = "docs/07-user-facing/USER_GUIDE.md"
PLANS_GENERATED_TS = "frontend/src/content/plans.generated.ts"
PRICING_TS = "frontend/src/domain/pricing.ts"

_TIER_WORD = r"(?P<tier>Free|Solo|Professional|Enterprise)"


@dataclass
class PlanFacts:
    """Plan facts read from plans.json. All money in cents."""

    prices: dict[str, dict[str, int]] = field(default_factory=dict)
    seat_prices: dict[str, dict[str, int]] = field(default_factory=dict)
    share_ttl_hours: dict[str, int] = field(default_factory=dict)

    @property
    def live_share_hours(self) -> set[int]:
        """Share lifetimes of the plans that can share (0 means no sharing)."""
        return {h for h in self.share_ttl_hours.values() if h > 0}


def _source_violation(rule: str, rel: str, message: str) -> Violation:
    return Violation(rule=rule, file=rel, line=0, message=message)


def _read_required(path: Path, rel: str, rule: str) -> tuple[str | None, list[Violation]]:
    """Read a required source, or return a violation saying why it could not be read."""
    try:
        return path.read_text(encoding="utf-8"), []
    except (OSError, UnicodeDecodeError) as exc:
        return None, [
            _source_violation(rule, rel, f"Required source could not be read ({exc.__class__.__name__}: {exc}).")
        ]


def _plan_facts_from_mapping(data: object) -> PlanFacts:
    """Build PlanFacts from a parsed plans mapping. Raises ValueError on a bad shape."""
    if not isinstance(data, dict) or not isinstance(data.get("tiers"), dict) or not data["tiers"]:
        raise ValueError('no "tiers" records')
    facts = PlanFacts()
    for tier, plan in data["tiers"].items():
        try:
            price = plan["price_cents"]
            facts.prices[tier] = {"monthly": int(price["monthly"]), "annual": int(price["annual"])}
            facts.share_ttl_hours[tier] = int(plan["entitlements"]["share_ttl_hours"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(
                f"tier {tier!r} has no price_cents.monthly/annual or entitlements.share_ttl_hours ({exc})"
            ) from exc
    seats = data.get("seat_price_cents")
    if not isinstance(seats, dict) or not seats:
        raise ValueError('no "seat_price_cents" records')
    for tier, price in seats.items():
        try:
            facts.seat_prices[tier] = {"monthly": int(price["monthly"]), "annual": int(price["annual"])}
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"seat price for {tier!r} has no monthly/annual ({exc})") from exc
    return facts


def _load_plan_facts(project_root: Path) -> tuple[PlanFacts | None, list[Violation]]:
    """Load backend/shared/plans.json with the JSON parser."""
    text, errors = _read_required(project_root / PLANS_JSON, PLANS_JSON, "plan_source")
    if text is None:
        return None, errors
    try:
        return _plan_facts_from_mapping(json.loads(text)), []
    except (json.JSONDecodeError, ValueError) as exc:
        return None, [
            _source_violation("plan_source", PLANS_JSON, f"Required source yields no usable plan records: {exc}.")
        ]


def _cents(raw: str) -> int:
    return int(raw.replace(",", "")) * 100


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _price_violation(rel: str, line: int, what: str, claimed: int, expected: int) -> Violation:
    return Violation(
        rule="pricing_consistency",
        file=rel,
        line=line,
        message=f"{what}: published ${claimed / 100:,.0f}, plans.json has ${expected / 100:,.0f}.",
    )


_TERMS_TIER_ROW = re.compile(
    r"<tr>\s*<td[^>]*>\s*" + _TIER_WORD + r"\s*</td>\s*<td[^>]*>(?P<price>[^<]*)</td>",
    re.IGNORECASE,
)
_MONTHLY = re.compile(r"\$(?P<n>[0-9][0-9,]*)\s*/\s*mo(?:nth)?\b", re.IGNORECASE)
_ANNUAL = re.compile(r"\$(?P<n>[0-9][0-9,]*)\s*/\s*(?:yr|year)\b", re.IGNORECASE)


def _check_terms_prices(facts: PlanFacts, text: str, rel: str) -> list[Violation]:
    """Compare the Terms page's subscription-tier table (section 8.1) with plans.json."""
    violations: list[Violation] = []
    seen: set[str] = set()
    for m in _TERMS_TIER_ROW.finditer(text):
        tier = m.group("tier").lower()
        if tier not in facts.prices:
            continue
        seen.add(tier)
        cell = m.group("price").strip()
        line = _line_of(text, m.start("price"))
        expected = facts.prices[tier]
        monthly, annual = _MONTHLY.search(cell), _ANNUAL.search(cell)
        if monthly is None and annual is None:
            plain = re.fullmatch(r"\$(?P<n>[0-9][0-9,]*)", cell)
            if plain is None:
                violations.append(
                    Violation(
                        "pricing_consistency",
                        rel,
                        line,
                        f"{tier} price cell {cell!r} states no price the guard can read.",
                    )
                )
                continue
            claimed = _cents(plain.group("n"))
            for interval in ("monthly", "annual"):
                if claimed != expected[interval]:
                    violations.append(_price_violation(rel, line, f"{tier} {interval}", claimed, expected[interval]))
            continue
        for interval, found in (("monthly", monthly), ("annual", annual)):
            if found is None:
                violations.append(
                    Violation(
                        "pricing_consistency", rel, line, f"{tier} price cell {cell!r} gives no {interval} price."
                    )
                )
            elif _cents(found.group("n")) != expected[interval]:
                violations.append(
                    _price_violation(rel, line, f"{tier} {interval}", _cents(found.group("n")), expected[interval])
                )
    missing = sorted(set(facts.prices) - seen)
    if missing:
        violations.append(
            _source_violation(
                "pricing_consistency",
                rel,
                f"Subscription-tier table yields no price row for {missing}; every plan in plans.json must be stated.",
            )
        )
    return violations


def _guide_cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _check_guide_prices(facts: PlanFacts, text: str, rel: str) -> list[Violation]:
    """Compare the user guide's plan table and seat-price lines with plans.json."""
    violations: list[Violation] = []
    columns: dict[int, str] | None = None
    compared: dict[str, set[str]] = {"monthly": set(), "annual": set()}
    seats_seen: set[str] = set()
    for i, line in enumerate(text.splitlines(), 1):
        if _HISTORICAL_MARKER.search(line):
            continue
        if line.strip().startswith("|"):
            cells = _guide_cells(line)
            header = {idx: c.lower() for idx, c in enumerate(cells) if c.lower() in facts.prices}
            if len(header) >= 2:
                columns = header
                continue
            if columns is None:
                continue
            label = cells[0].lower()
            interval = "monthly" if "price (monthly)" in label else "annual" if "price (annual)" in label else None
            if interval is None:
                continue
            for idx, tier in columns.items():
                if idx >= len(cells):
                    continue
                m = re.search(r"\$(?P<n>[0-9][0-9,]*)", cells[idx])
                if m is None:
                    violations.append(
                        Violation(
                            "pricing_consistency", rel, i, f"{tier} {interval} cell {cells[idx]!r} states no price."
                        )
                    )
                    continue
                compared[interval].add(tier)
                if _cents(m.group("n")) != facts.prices[tier][interval]:
                    violations.append(
                        _price_violation(
                            rel, i, f"{tier} {interval}", _cents(m.group("n")), facts.prices[tier][interval]
                        )
                    )
            continue
        seat = re.match(r"\s*[-*]\s+\*\*" + _TIER_WORD + r":\*\*.*\bseats?\b", line, re.IGNORECASE)
        if seat:
            tier = seat.group("tier").lower()
            if tier not in facts.seat_prices:
                continue
            monthly = re.search(r"\$(?P<n>[0-9][0-9,]*)\s*/\s*month", line)
            annual = re.search(r"\$(?P<n>[0-9][0-9,]*)\s*/\s*year", line)
            if monthly is None or annual is None:
                continue
            seats_seen.add(tier)
            for interval, found in (("monthly", monthly), ("annual", annual)):
                if _cents(found.group("n")) != facts.seat_prices[tier][interval]:
                    violations.append(
                        _price_violation(
                            rel,
                            i,
                            f"{tier} seat {interval}",
                            _cents(found.group("n")),
                            facts.seat_prices[tier][interval],
                        )
                    )
    for interval, tiers in compared.items():
        missing = sorted(set(facts.prices) - tiers)
        if missing:
            violations.append(
                _source_violation(
                    "pricing_consistency",
                    rel,
                    f"Plan table yields no {interval} price for {missing}; every plan in plans.json must be stated.",
                )
            )
    missing_seats = sorted(set(facts.seat_prices) - seats_seen)
    if missing_seats:
        violations.append(
            _source_violation("pricing_consistency", rel, f"No additional-seat price line found for {missing_seats}.")
        )
    return violations


# "24 hours on Professional", "48 on Enterprise", "24-hour ... on the Professional plan"
_SHARE_ON_TIER = re.compile(
    r"(?P<n>\d+)(?:[\s-]+hours?)?\s+(?:on|for)\s+(?:the\s+)?" + _TIER_WORD + r"\b", re.IGNORECASE
)
# "24 hours (Professional)"
_SHARE_PAREN_TIER = re.compile(r"(?P<n>\d+)[\s-]+hours?\s*\(\s*" + _TIER_WORD + r"\s*\)", re.IGNORECASE)
# "up to 48 hours": the longest lifetime any plan has
_SHARE_UP_TO = re.compile(r"\bup\s+to\s+(?P<n>\d+)[\s-]+hours?\b", re.IGNORECASE)
# "24 or 48 hours", "24 hours": each number must be a lifetime some plan has
_SHARE_ANY = re.compile(r"(?P<nums>\d+(?:\s*(?:,|or|and)\s*\d+)*)[\s-]+hours?\b", re.IGNORECASE)
_SHARE_CONTEXT = re.compile(r"\bshar(?:e|ed|ing)\b", re.IGNORECASE)


def _check_share_hours(facts: PlanFacts, text: str, rel: str, *, required: bool) -> list[Violation]:
    """Compare share-link lifetimes stated on share-related lines with plans.json.

    A lifetime attributed to a plan must equal that plan's share_ttl_hours. "Up to N
    hours" must equal the longest lifetime. Any other stated number of hours on a
    share line must be the lifetime of some plan that can share.
    """
    violations: list[Violation] = []
    live = facts.live_share_hours
    records = 0

    def flag(line: int, msg: str) -> None:
        violations.append(Violation("share_ttl_consistency", rel, line, msg))

    for i, line in enumerate(text.splitlines(), 1):
        if _HISTORICAL_MARKER.search(line) or not _SHARE_CONTEXT.search(line):
            continue
        taken: list[tuple[int, int]] = []

        def overlaps(span: tuple[int, int]) -> bool:
            return any(span[0] < b and a < span[1] for a, b in taken)

        for pattern in (_SHARE_PAREN_TIER, _SHARE_ON_TIER):
            for m in pattern.finditer(line):
                if overlaps(m.span()):
                    continue
                taken.append(m.span())
                records += 1
                tier = m.group("tier").lower()
                claimed = int(m.group("n"))
                expected = facts.share_ttl_hours.get(tier)
                if expected is None:
                    continue
                if claimed != expected:
                    flag(
                        i,
                        f"Share links on {tier}: published {claimed} hours, plans.json share_ttl_hours is {expected}.",
                    )
        for m in _SHARE_UP_TO.finditer(line):
            if overlaps(m.span()):
                continue
            taken.append(m.span())
            records += 1
            claimed = int(m.group("n"))
            longest = max(live, default=0)
            if claimed != longest:
                flag(
                    i,
                    f"Share links kept 'up to {claimed} hours': the longest share_ttl_hours in plans.json is {longest}.",
                )
        for m in _SHARE_ANY.finditer(line):
            if overlaps(m.span()):
                continue
            taken.append(m.span())
            for raw in re.findall(r"\d+", m.group("nums")):
                records += 1
                if int(raw) not in live:
                    flag(
                        i,
                        f"Share-link lifetime of {raw} hours is not a share_ttl_hours value in plans.json ({sorted(live)}).",
                    )
    if required and records == 0:
        violations.append(
            _source_violation(
                "share_ttl_consistency", rel, "Required source states no share-link lifetime the guard can read."
            )
        )
    return violations


def _check_generated_plans(facts: PlanFacts, text: str, rel: str) -> list[Violation]:
    """The frontend's generated plan data must carry the same prices and lifetimes."""
    marker = "export const PLANS: PlanFile = "
    idx = text.find(marker)
    if idx < 0:
        return [_source_violation("plan_source", rel, f"Required source has no {marker.strip()!r} literal.")]
    try:
        generated = _plan_facts_from_mapping(json.loads(text[idx + len(marker) :]))
    except (json.JSONDecodeError, ValueError) as exc:
        return [_source_violation("plan_source", rel, f"Required source yields no usable plan records: {exc}.")]
    violations: list[Violation] = []
    for name in ("prices", "seat_prices", "share_ttl_hours"):
        if getattr(generated, name) != getattr(facts, name):
            violations.append(
                _source_violation(
                    "pricing_consistency" if name != "share_ttl_hours" else "share_ttl_consistency",
                    rel,
                    f"{name} differs from plans.json ({getattr(generated, name)} vs {getattr(facts, name)}). Run scripts/generate_plans_ts.py.",
                )
            )
    return violations


def _check_plan_facts(project_root: Path) -> list[Violation]:
    """Compare plans.json with the Terms page, the user guide and the pricing data."""
    facts, violations = _load_plan_facts(project_root)
    if facts is None:
        return violations

    terms, errors = _read_required(project_root / TERMS_PAGE, TERMS_PAGE, "plan_source")
    violations += errors
    if terms is not None:
        violations += _check_terms_prices(facts, terms, TERMS_PAGE)
        violations += _check_share_hours(facts, terms, TERMS_PAGE, required=True)

    guide, errors = _read_required(project_root / USER_GUIDE, USER_GUIDE, "plan_source")
    violations += errors
    if guide is not None:
        violations += _check_guide_prices(facts, guide, USER_GUIDE)
        violations += _check_share_hours(facts, guide, USER_GUIDE, required=True)

    generated, errors = _read_required(project_root / PLANS_GENERATED_TS, PLANS_GENERATED_TS, "plan_source")
    violations += errors
    if generated is not None:
        violations += _check_generated_plans(facts, generated, PLANS_GENERATED_TS)

    # pricing.ts takes its prices from plans.generated.ts; its FAQ prose states share
    # lifetimes in words, so those are checked wherever they appear.
    pricing, errors = _read_required(project_root / PRICING_TS, PRICING_TS, "plan_source")
    violations += errors
    if pricing is not None:
        violations += _check_share_hours(facts, pricing, PRICING_TS, required=False)

    return violations


# ---------------------------------------------------------------------------
# Published retention, lockout and Free-plan numbers (pre-launch order 26, 16E)
# ---------------------------------------------------------------------------
#
# Each number a customer reads about how long data is kept (analysis summaries,
# security events, the preview cache, the currency rate table, backups), the
# login lockout and the Free plan's limits is compared with the constant it
# comes from, read from that source file (not from a copy). Every page that is
# supposed to state a fact must still state it: a page that no longer states it
# is a violation, so the check cannot pass by finding nothing. Every scanned page
# is checked wherever one of the phrasings appears, including the Terms and the
# Privacy page (read only; the guard never rewrites published or legal text).
#
# RETENTION_DAYS and the LOCKOUT_* settings can be overridden by environment
# variable; these checks compare with the code defaults, so a deploy that sets a
# different value makes the published text untrue without failing here.

FACT_RULE = "published_fact_consistency"


@dataclass(frozen=True)
class _SourceLocation:
    rel: str
    pattern: str  # one capture group: the number as written in the source
    divisor: int = 1  # seconds -> minutes (60) or hours (3600)


# Each source key names one published number. Where the number lives in more than
# one place (backup retention: the script default and the workflow default), every
# location must agree.
_FACT_SOURCES: dict[str, tuple[_SourceLocation, ...]] = {
    "retention_days": (_SourceLocation("backend/config.py", r"^DEFAULT_RETENTION_DAYS\s*=\s*(\d+)\b"),),
    "security_event_days": (
        _SourceLocation("backend/security_event_model.py", r"^SECURITY_EVENT_RETENTION_DAYS\s*=\s*(\d+)\b"),
    ),
    "preview_minutes": (_SourceLocation("backend/shared/preflight_cache.py", r"^TTL_SECONDS\s*=\s*(\d+)\b", 60),),
    "currency_hours": (_SourceLocation("backend/tool_session_model.py", r"\"currency_rates\":\s*(\d+)\b", 3600),),
    "currency_sweep_minutes": (
        _SourceLocation("backend/config.py", r"\"CLEANUP_TOOL_SESSION_INTERVAL_MINUTES\",\s*(\d+)\)"),
    ),
    "backup_daily": (
        _SourceLocation("scripts/pg_backup.py", r"^DEFAULT_KEEP_DAILY\s*=\s*(\d+)\b"),
        _SourceLocation(".github/workflows/backup-pg-dump.yml", r"inputs\.keep_daily\s*\|\|\s*'(\d+)'"),
    ),
    "backup_monthly": (
        _SourceLocation("scripts/pg_backup.py", r"^DEFAULT_KEEP_MONTHLY\s*=\s*(\d+)\b"),
        _SourceLocation(".github/workflows/backup-pg-dump.yml", r"inputs\.keep_monthly\s*\|\|\s*'(\d+)'"),
    ),
    "lockout_attempts": (
        _SourceLocation("backend/security_middleware.py", r"\"LOCKOUT_MAX_FAILED_ATTEMPTS\",\s*(\d+)\)"),
    ),
    "lockout_minutes": (_SourceLocation("backend/security_middleware.py", r"\"LOCKOUT_DURATION_MINUTES\",\s*(\d+)\)"),),
    "termination_days": (
        _SourceLocation("backend/cleanup_scheduler.py", r"^ACCOUNT_DELETION_DEADLINE\s*=\s*timedelta\(days=(\d+)\)"),
    ),
    "unverified_days": (
        _SourceLocation("backend/cleanup_scheduler.py", r"^UNVERIFIED_DELETION_AFTER\s*=\s*timedelta\(days=(\d+)\)"),
    ),
    # free_uploads / free_clients come from plans.json (see _load_fact_values).
}

_N = r"\d+|" + "|".join(_NUMBER_WORDS)

STORAGE_STATEMENT_TS = "frontend/src/content/storage-statement.ts"
TRUST_TS = "frontend/src/content/trust.ts"
APPROACH_PAGE = "frontend/src/app/(marketing)/approach/page.tsx"
PRIVACY_PAGE = "frontend/src/app/(marketing)/privacy/page.tsx"
MULTI_CURRENCY_PAGE = "frontend/src/app/tools/multi-currency/page.tsx"
CURRENCY_PANEL = "frontend/src/components/currencyRates/CurrencyRatePanel.tsx"
DATA_HANDLING_DOC = "docs/04-compliance/DATA_HANDLING_ARCHITECTURE.md"
SECURITY_POLICY_DOC = "docs/04-compliance/SECURITY_POLICY.md"
AUDIT_LOGGING_DOC = "docs/04-compliance/AUDIT_LOGGING_AND_EVIDENCE_RETENTION.md"
DPA_DOC = "docs/04-compliance/DATA_PROCESSING_ADDENDUM.md"
ACCESS_CONTROL_DOC = "docs/04-compliance/ACCESS_CONTROL_POLICY.md"
SUBPROCESSOR_DOC = "docs/04-compliance/SUBPROCESSOR_LIST.md"

# Every page scanned for every phrasing below.
FACT_PAGES: tuple[str, ...] = (
    STORAGE_STATEMENT_TS,
    TRUST_TS,
    PRICING_TS,
    APPROACH_PAGE,
    TERMS_PAGE,
    PRIVACY_PAGE,
    MULTI_CURRENCY_PAGE,
    CURRENCY_PANEL,
    USER_GUIDE,
    DATA_HANDLING_DOC,
    SECURITY_POLICY_DOC,
    AUDIT_LOGGING_DOC,
    DPA_DOC,
    ACCESS_CONTROL_DOC,
    SUBPROCESSOR_DOC,
)


@dataclass(frozen=True)
class _PublishedFact:
    name: str
    # Phrasings. Named groups are source keys; each captured number must equal it.
    patterns: tuple[str, ...]
    # Pages that must state every number of this fact at least once.
    required: tuple[str, ...]

    @property
    def keys(self) -> set[str]:
        return {k for p in self.patterns for k in re.compile(p).groupindex}


PUBLISHED_FACTS: tuple[_PublishedFact, ...] = (
    _PublishedFact(
        "analysis-summary retention",
        (
            rf"\b(?P<retention_days>{_N})\s+days,?\s+then\s+archived\b",
            rf"\barchived\s+after\s+(?P<retention_days>{_N})\s+days\b",
            rf"\bafter\s+(?P<retention_days>{_N})\s+days\s+they\s+are\s+archived\b",
            # Privacy §1.3 and §5 (pre-launch order 42)
            rf"\barchived\s+\(hidden\)\s+after\s+(?P<retention_days>{_N})\s+days\b",
            rf"\bolder\s+than\s+(?P<retention_days>{_N})\s+days\s+are\s+archived\b",
        ),
        (PRIVACY_PAGE, USER_GUIDE, DATA_HANDLING_DOC, AUDIT_LOGGING_DOC),
    ),
    _PublishedFact(
        "security-event retention",
        (
            rf"\bsecurity[_\s]+events\b[^.]{{0,40}}?\b(?P<security_event_days>{_N})\s+days\b",
            rf"\bsecurity\s+log\b[^'`]{{0,400}}?\bkept\s+for\s+up\s+to\s+(?P<security_event_days>{_N})\s+days\b",
            # Privacy §5 and summary table (pre-launch order 42)
            rf"\bsecurity-log\s+entries\b[^.]{{0,120}}?\buntil\s+they\s+are\s+(?P<security_event_days>{_N})\s+days\s+old\b",
            rf"\b(?P<security_event_days>{_N})\s+days,\s+then\s+deleted\b",
        ),
        (STORAGE_STATEMENT_TS, PRIVACY_PAGE, DATA_HANDLING_DOC, SECURITY_POLICY_DOC, AUDIT_LOGGING_DOC, DPA_DOC),
    ),
    _PublishedFact(
        "preview lifetime",
        (rf"\bpreview(?:s|ed)?\b[^.]{{0,160}}?\bup\s+to\s+(?P<preview_minutes>{_N})\s+minutes\b",),
        (
            STORAGE_STATEMENT_TS,
            TRUST_TS,
            APPROACH_PAGE,
            TERMS_PAGE,
            PRIVACY_PAGE,
            USER_GUIDE,
            DATA_HANDLING_DOC,
            SECURITY_POLICY_DOC,
            DPA_DOC,
        ),
    ),
    _PublishedFact(
        "currency rate table lifetime",
        (
            rf"\bfor\s+(?P<currency_hours>{_N})\s+hours?\b[^.]{{0,200}}?\bdeleted\s+within\s+"
            rf"(?P<currency_sweep_minutes>{_N})\s+minutes\b",
            # Privacy §1.3 table (pre-launch order 42)
            rf"\b(?P<currency_hours>{_N})\s+hours?,\s+then\s+deleted\s+within\s+(?P<currency_sweep_minutes>{_N})\s+minutes\b",
            # the retired phrasing, still checked if it comes back
            rf"\b(?:rate\s+tables?|rates)\b[^.]{{0,80}}?\bup\s+to\s+(?P<currency_hours>{_N})\s+hours?\b",
        ),
        (
            STORAGE_STATEMENT_TS,
            TERMS_PAGE,
            PRIVACY_PAGE,
            MULTI_CURRENCY_PAGE,
            CURRENCY_PANEL,
            USER_GUIDE,
            DATA_HANDLING_DOC,
            SECURITY_POLICY_DOC,
            DPA_DOC,
        ),
    ),
    _PublishedFact(
        "backup retention",
        (rf"\b(?P<backup_daily>{_N})\s+daily\s+(?:and|\+|&)\s+(?P<backup_monthly>{_N})\s+monthly\b",),
        (
            STORAGE_STATEMENT_TS,
            TRUST_TS,
            APPROACH_PAGE,
            TERMS_PAGE,
            PRIVACY_PAGE,
            DATA_HANDLING_DOC,
            SECURITY_POLICY_DOC,
            DPA_DOC,
        ),
    ),
    _PublishedFact(
        "deletion after termination",
        (rf"\bdeleted\s+within\s+(?P<termination_days>{_N})\s+days\s+of\s+termination\b",),
        (TERMS_PAGE, DPA_DOC),
    ),
    _PublishedFact(
        "deletion of an unverified account",
        (rf"\bverify\s+your\s+email\s+address\s+within\s+(?P<unverified_days>{_N})\s+days\s+of\s+signing\s+up\b",),
        (PRIVACY_PAGE,),
    ),
    _PublishedFact(
        "login lockout",
        (
            rf"\b(?P<lockout_attempts>{_N})\s+failed\s+(?:login\s+)?(?:attempts|logins)\s+lock\s+(?:an|the)\s+"
            rf"account\s+for\s+(?P<lockout_minutes>{_N})\s+minutes\b",
        ),
        (TRUST_TS, SECURITY_POLICY_DOC),
    ),
    _PublishedFact(
        "Free plan limits",
        (
            # Terms §8.1: "limited diagnostics (10/mo, 3 clients)"
            rf"\((?P<free_uploads>{_N})/mo,\s*(?P<free_clients>{_N})\s+clients\)",
            # pricing FAQ: "Free tier ... up to 10 uploads per month and 3 clients"
            rf"\bFree\s+tier\b[^.]{{0,120}}?\bup\s+to\s+(?P<free_uploads>{_N})\s+uploads\s+per\s+month\s+and\s+"
            rf"(?P<free_clients>{_N})\s+clients\b",
            # user guide: "Free plans allow 10 uploads per month"
            rf"\bFree\s+plans\s+allow\s+(?P<free_uploads>{_N})\s+uploads\b",
            # user guide plan table: Free is the first column
            rf"\|\s*\*\*Uploads/month\*\*\s*\|\s*(?P<free_uploads>{_N})\s*\|",
            rf"\|\s*\*\*Clients\*\*\s*\|\s*(?P<free_clients>{_N})\s*\|",
            # access control policy: "| **Free** | ...; 10 uploads a month; 3 clients;"
            rf"\*\*Free\*\*\s*\|[^|\n]*?\b(?P<free_uploads>{_N})\s+uploads\s+a\s+month;\s*"
            rf"(?P<free_clients>{_N})\s+clients\b",
        ),
        (TERMS_PAGE, PRICING_TS, USER_GUIDE, ACCESS_CONTROL_DOC),
    ),
)


def _load_fact_values(project_root: Path) -> tuple[dict[str, int], list[Violation]]:
    """Read every published number's source. A source that can't be read or parsed is a violation."""
    values: dict[str, int] = {}
    violations: list[Violation] = []
    cache: dict[str, str | None] = {}
    for key, locations in _FACT_SOURCES.items():
        found: list[tuple[str, int]] = []
        for loc in locations:
            if loc.rel not in cache:
                text, errors = _read_required(project_root / loc.rel, loc.rel, FACT_RULE)
                cache[loc.rel] = text
                violations += errors
            text = cache[loc.rel]
            if text is None:
                continue
            m = re.search(loc.pattern, text, re.MULTILINE)
            if m is None:
                violations.append(
                    _source_violation(FACT_RULE, loc.rel, f"Required source has no value for {key} ({loc.pattern!r}).")
                )
                continue
            raw = int(m.group(1))
            if raw % loc.divisor:
                violations.append(
                    _source_violation(
                        FACT_RULE,
                        loc.rel,
                        f"{key}: {raw} is not a whole number of units of {loc.divisor}; published text can't state it.",
                    )
                )
                continue
            found.append((loc.rel, raw // loc.divisor))
        if not found:
            continue
        if len({v for _, v in found}) > 1:
            violations.append(
                _source_violation(
                    FACT_RULE, found[0][0], f"{key}: the sources disagree ({', '.join(f'{r}={v}' for r, v in found)})."
                )
            )
            continue
        values[key] = found[0][1]

    plans_text, errors = _read_required(project_root / PLANS_JSON, PLANS_JSON, FACT_RULE)
    violations += errors
    if plans_text is not None:
        try:
            free = json.loads(plans_text)["tiers"]["free"]["entitlements"]
            values["free_uploads"] = int(free["uploads_per_month"])
            values["free_clients"] = int(free["max_clients"])
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            violations.append(
                _source_violation(FACT_RULE, PLANS_JSON, f"Required source has no Free plan limits ({exc!r}).")
            )
    return values, violations


def _check_published_facts(project_root: Path) -> list[Violation]:
    """Compare published retention, lockout and Free-plan numbers with their sources."""
    values, violations = _load_fact_values(project_root)
    pages: dict[str, str] = {}
    for rel in FACT_PAGES:
        text, errors = _read_required(project_root / rel, rel, FACT_RULE)
        violations += errors
        if text is not None:
            pages[rel] = text

    for fact in PUBLISHED_FACTS:
        compiled = [re.compile(p, re.IGNORECASE) for p in fact.patterns]
        for rel, text in pages.items():
            seen: set[str] = set()
            for pattern in compiled:
                for m in pattern.finditer(text):
                    if _HISTORICAL_MARKER.search(text[m.start() : text.find("\n", m.end())]):
                        continue
                    for key, raw in m.groupdict().items():
                        if raw is None:
                            continue
                        seen.add(key)
                        claimed = _claimed_count(raw)
                        expected = values.get(key)
                        if expected is None or claimed == expected:
                            continue
                        violations.append(
                            Violation(
                                FACT_RULE,
                                rel,
                                _line_of(text, m.start()),
                                f"{fact.name}: published {raw!r} for {key}, the source says {expected}.",
                            )
                        )
            if rel in fact.required:
                missing = sorted(fact.keys - seen)
                if missing:
                    violations.append(
                        _source_violation(
                            FACT_RULE,
                            rel,
                            f"{fact.name}: this page should state {', '.join(missing)} and no longer does "
                            "(or states it in a phrasing the guard does not read).",
                        )
                    )
    return violations


# ---------------------------------------------------------------------------
# Main runner
# ---------------------------------------------------------------------------


def format_github_annotations(violations: list[Violation]) -> str:
    """Format violations as GitHub Actions ::error annotations."""
    lines = []
    for v in violations:
        lines.append(f"::error file={v.file},line={v.line}::[{v.rule}] {v.message}")
    return "\n".join(lines)


def format_summary(violations: list[Violation]) -> str:
    """Format a human-readable summary table."""
    if not violations:
        return "Documentation Consistency Guard: ALL CHECKS PASSED"
    lines = [
        f"Documentation Consistency Guard: {len(violations)} violation(s) found",
        "",
        f"{'Rule':<30} {'File':<50} {'Line':>5}  Message",
        "-" * 130,
    ]
    for v in violations:
        lines.append(f"{v.rule:<30} {v.file:<50} {v.line:>5}  {v.message}")
    return "\n".join(lines)


def run_checks(backend_root: Path) -> list[Violation]:
    """Run all documentation consistency checks."""
    project_root = backend_root.parent
    violations: list[Violation] = []

    # Parse code truth
    code_tiers = _parse_user_tier_enum(backend_root)
    jwt_default = _parse_jwt_default(backend_root)
    tool_count = _parse_marketing_tool_count(backend_root)

    # Doc files to check
    security_policy = project_root / "docs" / "04-compliance" / "SECURITY_POLICY.md"
    terms_of_service = project_root / "docs" / "04-compliance" / "TERMS_OF_SERVICE.md"

    # 1. Tier name checks
    if security_policy.exists():
        violations.extend(
            _check_tier_names_in_doc(
                code_tiers,
                security_policy,
                "docs/04-compliance/SECURITY_POLICY.md",
            )
        )
    if terms_of_service.exists():
        violations.extend(
            _check_tier_names_in_doc(
                code_tiers,
                terms_of_service,
                "docs/04-compliance/TERMS_OF_SERVICE.md",
            )
        )

    # 2. JWT expiry check
    if jwt_default is not None and security_policy.exists():
        violations.extend(
            _check_jwt_expiry_in_doc(
                jwt_default,
                security_policy,
                "docs/04-compliance/SECURITY_POLICY.md",
            )
        )

    # 3. Plan prices, seat prices and share lifetimes (pre-launch order 29, 29A)
    violations.extend(_check_plan_facts(project_root))

    # 3b. Retention, lockout and Free-plan numbers (pre-launch order 26, 16E)
    violations.extend(_check_published_facts(project_root))

    # 4. Aggregate tool-count consistency (Sprint 784; customer copy added 789b)
    if tool_count is not None:
        violations.extend(_check_api_description(tool_count, backend_root))
        violations.extend(_check_code_surfaces(tool_count, project_root))
        violations.extend(_check_customer_copy(tool_count, project_root))
        # Sprint 784c: per-tool test counts in the user guide.
        registry_counts = _parse_tool_test_counts(backend_root)
        violations.extend(
            _check_tool_test_counts_in_guide(
                registry_counts,
                project_root / "docs" / "07-user-facing" / "USER_GUIDE.md",
                "docs/07-user-facing/USER_GUIDE.md",
            )
        )
        for rel in TOOL_COUNT_DOCS:
            doc = project_root / rel
            if doc.exists():
                violations.extend(_check_tool_count_in_doc(tool_count, doc, rel))

    return violations


def main() -> int:
    """Entry point. Returns exit code."""
    script_dir = Path(__file__).resolve().parent
    backend_root = script_dir.parent  # guards/ is inside backend/

    violations = run_checks(backend_root)

    if violations:
        print(format_github_annotations(violations))
        print()
    print(format_summary(violations))

    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
