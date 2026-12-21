"""Related party and intercompany account detection."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

from account_classifier import AccountClassifier
from audit.classification import build_display_name, resolve_category
from classification_rules import (
    CATEGORY_DISPLAY_NAMES,
    INTERCOMPANY_KEYWORDS,
    RELATED_PARTY_EXCLUSION_KEYWORDS,
    RELATED_PARTY_KEYWORDS,
    AccountCategory,
)
from shared.monetary import BALANCE_TOLERANCE
from shared.rule_basis import materiality_param, rule_ref

# Evaluation P2-10: "Loan from Officer", "Loans from Directors", "Note Payable - Owner" were
# not flagged — the keyword list had only fixed phrases ("officer loan", "note payable — officer"
# with an em-dash). A borrowing or advance word together with a party word, in any order and
# with any separator, is a related-party balance. A party word alone ("Officer Salaries",
# "Owner's Investment") is not.
_RP_INSTRUMENT_RE = re.compile(r"\b(loans?|notes?|advances?|due to|due from|receivables?|payables?)\b")
_RP_PARTY_RE = re.compile(
    r"\b(officers?|directors?|shareholders?|stockholders?|owners?|members?|partners?|principals?)\b"
)
_RP_PATTERN_WEIGHT = 0.90


def _related_party_by_pattern(search_text: str) -> str | None:
    """The matched "instrument + party" words, or None."""
    instrument = _RP_INSTRUMENT_RE.search(search_text)
    party = _RP_PARTY_RE.search(search_text)
    if instrument and party:
        return f"{instrument.group(1)} + {party.group(1)}"
    return None


def detect_related_party_accounts(
    account_balances: dict[str, dict[str, float]],
    materiality_threshold: float,
    classifier: AccountClassifier,
    provided_account_types: dict[str, str],
    provided_account_names: dict[str, str],
) -> list[dict[str, Any]]:
    """Detect accounts indicating related party activity."""
    findings: list[dict[str, Any]] = []
    for account_key, balances in account_balances.items():
        net_balance = balances["debit"] - balances["credit"]
        if abs(Decimal(str(net_balance))) < BALANCE_TOLERANCE:
            continue

        display = build_display_name(account_key, provided_account_names)
        search_text = display.lower()

        if any(excl in search_text for excl in RELATED_PARTY_EXCLUSION_KEYWORDS):
            continue

        matched = []
        weight = 0.0
        for keyword, kw_weight, is_phrase in RELATED_PARTY_KEYWORDS:
            if keyword in search_text:
                matched.append(keyword)
                weight = max(weight, kw_weight)
        by_pattern = _related_party_by_pattern(provided_account_names.get(account_key, "").lower() or search_text)
        if by_pattern and by_pattern not in matched:
            matched.append(by_pattern)
            weight = max(weight, _RP_PATTERN_WEIGHT)

        if not matched:
            continue

        abs_amount = abs(net_balance)
        category = resolve_category(
            account_key,
            net_balance,
            provided_account_types,
            provided_account_names,
            classifier,
        )
        is_material = abs_amount >= materiality_threshold

        findings.append(
            {
                "account": display,
                "type": CATEGORY_DISPLAY_NAMES.get(category, "Unknown"),
                "issue": "Related party balance \u2014 requires ASC 850 disclosure assessment",
                "amount": round(abs_amount, 2),
                "debit": round(balances["debit"], 2),
                "credit": round(balances["credit"], 2),
                "materiality": "material" if is_material else "immaterial",
                "category": category.value,
                "confidence": weight,
                "matched_keywords": matched,
                "requires_review": True,
                "anomaly_type": "related_party",
                "rules": [rule_ref("Related-party accounts", materiality_param(materiality_threshold))],
                "severity": "high" if is_material else "medium",
                "suggestions": [],
            }
        )

    return findings


def detect_intercompany_imbalances(
    account_balances: dict[str, dict[str, float]],
    materiality_threshold: float,
    classifier: AccountClassifier,
    provided_account_types: dict[str, str],
    provided_account_names: dict[str, str],
    counterparty_mapping: dict[str, str] | None = None,
    mapping_source: str = "none",
) -> list[dict[str, Any]]:
    """Detect intercompany accounts with elimination gaps.

    Sprint 764 \u2014 layered detection.  When ``counterparty_mapping`` is
    supplied (resolved via ``shared.intercompany_resolver``), the metadata
    path is consulted first for each candidate account; the heuristic
    separator parser only runs when metadata does not name the
    counterparty.  Each finding carries:

    - ``detection_method``: ``"metadata_exact"`` | ``"heuristic_separator"``
      | ``"heuristic_keyword"`` \u2014 explainability for ISA 230 documentation.
    - ``mapping_source``: ``"request"`` | ``"engagement"`` | ``"none"`` \u2014
      where the metadata mapping originated.
    - ``confidence``: 1.0 for metadata-exact matches, 0.85 for separator-
      parsed heuristic matches, 0.65 for keyword-only matches with no
      counterparty extracted.

    Backward-compatible: when ``counterparty_mapping`` is ``None`` or
    empty and ``mapping_source == "none"``, behavior matches the legacy
    heuristic-only path with appropriate detection_method labels.
    """
    mapping = counterparty_mapping or {}

    def _metadata_lookup(account_key: str, display: str) -> str | None:
        """Resolve a counterparty from the supplied mapping.

        Tries multiple key shapes because the display string is
        ``"{account_key} — {provided_name}"`` (em-dash join) when a
        provided name exists.  Auditors typically populate the mapping
        with the bare provided name, not the joined display.
        """
        if not mapping:
            return None
        candidates = [display.lower(), account_key.lower()]
        provided = provided_account_names.get(account_key)
        if provided:
            candidates.append(provided.lower())
        for key in candidates:
            if key in mapping:
                return mapping[key]
        return None

    ic_accounts: list[tuple[str, str, float, dict, str | None]] = []
    for account_key, balances in account_balances.items():
        net_balance = balances["debit"] - balances["credit"]
        if abs(Decimal(str(net_balance))) < BALANCE_TOLERANCE:
            continue

        display = build_display_name(account_key, provided_account_names)
        search_text = display.lower()

        # Metadata-flagged accounts always count as IC even if they don't
        # contain a keyword (auditor judgment overrides the heuristic).
        metadata_cp = _metadata_lookup(account_key, display)
        if not metadata_cp and any(kw in search_text for kw, _w, _p in INTERCOMPANY_KEYWORDS):
            # Evaluation P2-10: "Management Fee Income - Affiliate" (revenue) was described as an
            # "intercompany payable ... no offsetting receivable". The receivable/payable pairing
            # is for balance-sheet accounts; income and expense are not paired here.
            ic_category = resolve_category(
                account_key, net_balance, provided_account_types, provided_account_names, classifier
            )
            if ic_category in (AccountCategory.REVENUE, AccountCategory.EXPENSE):
                continue
        if metadata_cp or any(kw in search_text for kw, _w, _p in INTERCOMPANY_KEYWORDS):
            ic_accounts.append((account_key, display, net_balance, balances, metadata_cp))

    if not ic_accounts:
        return []

    def _extract_counterparty_heuristic(name: str) -> str:
        lower = name.lower()
        for sep in [" \u2014 ", " \u2013 ", " - ", "\u2014", "\u2013", "-"]:
            if sep in lower:
                parts = lower.split(sep)
                cp = parts[-1].strip()
                if cp and cp not in ("receivable", "payable", "loan"):
                    return cp
        return ""

    # Layered counterparty resolution per account: metadata first, then
    # heuristic.  The fifth element of each ic_accounts tuple carries the
    # already-resolved metadata counterparty (or None).
    counterparty_groups: dict[str, list[tuple[str, str, float, dict, str]]] = {}
    for key, display, net, bals, metadata_cp in ic_accounts:
        if metadata_cp:
            cp = metadata_cp.lower()
            method = "metadata_exact"
        else:
            # Sprint 916: read the account's own name, not the display. With a
            # code column the display is "{code} — {name}", and the em-dash
            # separator then made the whole name the counterparty ("1850 —
            # Intercompany Receivable - Affiliate" → "intercompany receivable
            # - affiliate"), so a receivable and payable never paired.
            heuristic_cp = _extract_counterparty_heuristic(provided_account_names.get(key) or display)
            if heuristic_cp:
                cp = heuristic_cp
                method = "heuristic_separator"
            else:
                cp = ""
                method = "heuristic_keyword"
        if cp:
            counterparty_groups.setdefault(cp, []).append((key, display, net, bals, method))

    findings: list[dict[str, Any]] = []
    for cp_name, accounts in counterparty_groups.items():
        net_total = sum(net for _, _, net, _, _ in accounts)
        if abs(Decimal(str(net_total))) < BALANCE_TOLERANCE:
            continue

        has_debit = any(net > 0 for _, _, net, _, _ in accounts)
        has_credit = any(net < 0 for _, _, net, _, _ in accounts)

        if has_debit and has_credit:
            issue = f"Intercompany elimination gap of ${abs(net_total):,.2f} with {cp_name.title()}"
        elif has_debit:
            issue = f"Intercompany receivable from {cp_name.title()} \u2014 no offsetting payable found"
        else:
            issue = f"Intercompany payable to {cp_name.title()} \u2014 no offsetting receivable found"

        for key, display, net, bals, method in accounts:
            if abs(net) < 0.01:
                continue
            abs_amount = abs(net)
            category = resolve_category(
                key,
                net,
                provided_account_types,
                provided_account_names,
                classifier,
            )
            is_material = abs_amount >= materiality_threshold

            # Confidence reflects detection quality: metadata is auditor-
            # vetted (1.0); heuristic separator parsing is reliable but
            # not authoritative (0.85); keyword-only with no counterparty
            # is the weakest signal (0.65).
            if method == "metadata_exact":
                confidence = 1.0
            elif method == "heuristic_separator":
                confidence = 0.85
            else:
                confidence = 0.65

            findings.append(
                {
                    "account": display,
                    "type": CATEGORY_DISPLAY_NAMES.get(category, "Unknown"),
                    "issue": issue,
                    "amount": round(abs_amount, 2),
                    "debit": round(bals["debit"], 2),
                    "credit": round(bals["credit"], 2),
                    "materiality": "material" if is_material else "immaterial",
                    "category": category.value,
                    "confidence": confidence,
                    "matched_keywords": ["intercompany"],
                    "requires_review": True,
                    "anomaly_type": "intercompany_imbalance",
                    "rules": [rule_ref("Intercompany imbalance (single TB)", materiality_param(materiality_threshold))],
                    "severity": "high" if is_material else "medium",
                    "suggestions": [],
                    "cross_reference_note": f"Counterparty: {cp_name.title()} \u2014 net exposure: ${abs(net_total):,.2f}",
                    # Sprint 764: explainability fields.
                    "detection_method": method,
                    "mapping_source": mapping_source,
                }
            )

    return findings
